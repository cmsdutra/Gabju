"""Cache SQLite com TTL por fonte e cliente HTTP resiliente (timeout + backoff exponencial)."""

from __future__ import annotations

import json
import sqlite3
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class CacheTriagem:
    """Gerencia o cache SQLite em `diretório temporário`.

    Guarda tanto metadados/payloads JSON por chave (ex.: consultas e-NatJus,
    listas Conitec/PCDT/RENAME) quanto a tabela indexada de medicamentos da Anvisa
    para consultas locais em milissegundos.
    """

    def __init__(self, caminho: Path) -> None:
        self.caminho = Path(caminho)
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        self._inicializar()

    def _conectar(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.caminho))
        conn.row_factory = sqlite3.Row
        return conn

    def _inicializar(self) -> None:
        with self._conectar() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS cache_kv (
                    fonte TEXT NOT NULL,
                    chave TEXT NOT NULL,
                    atualizado_em REAL NOT NULL,
                    payload_json TEXT NOT NULL,
                    PRIMARY KEY (fonte, chave)
                );

                CREATE TABLE IF NOT EXISTS anvisa_medicamentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome_produto TEXT,
                    nome_produto_norm TEXT,
                    principio_ativo TEXT,
                    principio_ativo_norm TEXT,
                    numero_registro TEXT,
                    numero_processo TEXT,
                    situacao_registro TEXT,
                    categoria_regulatoria TEXT,
                    classe_terapeutica TEXT,
                    empresa_detentora TEXT,
                    data_vencimento TEXT,
                    data_finalizacao TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_anvisa_principio
                    ON anvisa_medicamentos (principio_ativo_norm);
                CREATE INDEX IF NOT EXISTS idx_anvisa_produto
                    ON anvisa_medicamentos (nome_produto_norm);

                CREATE TABLE IF NOT EXISTS cmed_precos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    substancia TEXT,
                    substancia_norm TEXT,
                    produto TEXT,
                    produto_norm TEXT,
                    laboratorio TEXT,
                    registro TEXT,
                    apresentacao TEXT,
                    tipo_produto TEXT,
                    pf_0 REAL,
                    pf_18 REAL,
                    pf_20 REAL,
                    cap TEXT,
                    confaz_87 TEXT,
                    icms_0 TEXT,
                    restricao_hospitalar TEXT,
                    tarja TEXT
                );

                CREATE INDEX IF NOT EXISTS idx_cmed_substancia
                    ON cmed_precos (substancia_norm);
                CREATE INDEX IF NOT EXISTS idx_cmed_produto
                    ON cmed_precos (produto_norm);
                """
            )
            # Migração leve caso o banco SQLite já exista sem a coluna numero_processo
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(anvisa_medicamentos)").fetchall()}
            if "numero_processo" not in cols:
                conn.execute("ALTER TABLE anvisa_medicamentos ADD COLUMN numero_processo TEXT DEFAULT ''")
                conn.execute("DELETE FROM cache_kv WHERE fonte = 'anvisa' AND chave = '__meta__'")

    def obter_kv(self, fonte: str, chave: str, ttl_horas: float) -> tuple[Any | None, float | None]:
        """Retorna `(dados, timestamp)` se o item existir e estiver dentro do TTL."""
        agora = time.time()
        ttl_seg = ttl_horas * 3600.0
        with self._conectar() as conn:
            row = conn.execute(
                "SELECT atualizado_em, payload_json FROM cache_kv WHERE fonte = ? AND chave = ?",
                (fonte, chave),
            ).fetchone()
            if row is None:
                return None, None
            if (agora - float(row["atualizado_em"])) > ttl_seg:
                return None, float(row["atualizado_em"])
            return json.loads(row["payload_json"]), float(row["atualizado_em"])

    def salvar_kv(self, fonte: str, chave: str, dados: Any) -> float:
        """Grava ou atualiza um registro JSON no cache e retorna o timestamp."""
        agora = time.time()
        payload = json.dumps(dados, ensure_ascii=False)
        with self._conectar() as conn:
            conn.execute(
                """
                INSERT INTO cache_kv (fonte, chave, atualizado_em, payload_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(fonte, chave) DO UPDATE SET
                    atualizado_em = excluded.atualizado_em,
                    payload_json = excluded.payload_json
                """,
                (fonte, chave, agora, payload),
            )
        return agora

    def anvisa_valida(self, ttl_horas: float) -> tuple[bool, float | None]:
        """Indica se a tabela indexada da Anvisa está populada e dentro do TTL."""
        meta, ts = self.obter_kv("anvisa", "__meta__", ttl_horas)
        return (meta is not None and meta.get("total", 0) > 0), ts

    def substituir_anvisa(self, registros: list[tuple[Any, ...]]) -> float:
        """Substitui toda a tabela `anvisa_medicamentos` numa única transação."""
        agora = time.time()
        with self._conectar() as conn:
            conn.execute("DELETE FROM anvisa_medicamentos")
            conn.executemany(
                """
                INSERT INTO anvisa_medicamentos (
                    nome_produto, nome_produto_norm, principio_ativo, principio_ativo_norm,
                    numero_registro, numero_processo, situacao_registro, categoria_regulatoria,
                    classe_terapeutica, empresa_detentora, data_vencimento, data_finalizacao
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                registros,
            )
            conn.execute(
                """
                INSERT INTO cache_kv (fonte, chave, atualizado_em, payload_json)
                VALUES ('anvisa', '__meta__', ?, ?)
                ON CONFLICT(fonte, chave) DO UPDATE SET
                    atualizado_em = excluded.atualizado_em,
                    payload_json = excluded.payload_json
                """,
                (agora, json.dumps({"total": len(registros)})),
            )
        return agora

    def consultar_anvisa_sql(self, termo_norm: str) -> list[dict[str, Any]]:
        """Busca candidatos na tabela indexada da Anvisa usando LIKE em princípio ativo e nome."""
        padrao = f"%{termo_norm}%"
        # Prefixo de 5 letras para capturar variações aproximadas sem varrer tudo
        prefixo = f"%{termo_norm[:5]}%" if len(termo_norm) >= 5 else padrao
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT nome_produto, principio_ativo, numero_registro, numero_processo,
                       situacao_registro, categoria_regulatoria, classe_terapeutica,
                       empresa_detentora, data_vencimento, data_finalizacao
                FROM anvisa_medicamentos
                WHERE principio_ativo_norm LIKE ?
                   OR nome_produto_norm LIKE ?
                   OR principio_ativo_norm LIKE ?
                LIMIT 500
                """,
                (padrao, padrao, prefixo),
            ).fetchall()
            return [dict(r) for r in rows]

    def cmed_valida(self, ttl_horas: float) -> tuple[bool, float | None]:
        """Indica se a tabela indexada da CMED está populada e dentro do TTL."""
        meta, ts = self.obter_kv("cmed", "__meta__", ttl_horas)
        return (meta is not None and meta.get("total", 0) > 0), ts

    def substituir_cmed(self, registros: list[tuple[Any, ...]]) -> float:
        """Substitui toda a tabela `cmed_precos` numa única transação."""
        agora = time.time()
        with self._conectar() as conn:
            conn.execute("DELETE FROM cmed_precos")
            conn.executemany(
                """
                INSERT INTO cmed_precos (
                    substancia, substancia_norm, produto, produto_norm, laboratorio,
                    registro, apresentacao, tipo_produto, pf_0, pf_18, pf_20,
                    cap, confaz_87, icms_0, restricao_hospitalar, tarja
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                registros,
            )
            conn.execute(
                """
                INSERT INTO cache_kv (fonte, chave, atualizado_em, payload_json)
                VALUES ('cmed', '__meta__', ?, ?)
                ON CONFLICT(fonte, chave) DO UPDATE SET
                    atualizado_em = excluded.atualizado_em,
                    payload_json = excluded.payload_json
                """,
                (agora, json.dumps({"total": len(registros)})),
            )
        return agora

    def consultar_cmed_sql(self, termo_norm: str) -> list[dict[str, Any]]:
        """Busca candidatos na tabela indexada da CMED por substância ou produto."""
        padrao = f"%{termo_norm}%"
        prefixo = f"%{termo_norm[:5]}%" if len(termo_norm) >= 5 else padrao
        with self._conectar() as conn:
            rows = conn.execute(
                """
                SELECT substancia, produto, laboratorio, registro, apresentacao,
                       tipo_produto, pf_0, pf_18, pf_20, cap, confaz_87, icms_0,
                       restricao_hospitalar, tarja
                FROM cmed_precos
                WHERE substancia_norm LIKE ?
                   OR produto_norm LIKE ?
                   OR substancia_norm LIKE ?
                LIMIT 500
                """,
                (padrao, padrao, prefixo),
            ).fetchall()
            return [dict(r) for r in rows]

    def limpar(self, fonte: str | None = None) -> int:
        """Limpa todo o cache ou apenas uma fonte específica. Retorna linhas removidas."""
        with self._conectar() as conn:
            removidos = 0
            if fonte is None:
                removidos += conn.execute("DELETE FROM cache_kv").rowcount
                removidos += conn.execute("DELETE FROM anvisa_medicamentos").rowcount
                removidos += conn.execute("DELETE FROM cmed_precos").rowcount
            else:
                removidos += conn.execute("DELETE FROM cache_kv WHERE fonte = ?", (fonte,)).rowcount
                if fonte == "anvisa":
                    removidos += conn.execute("DELETE FROM anvisa_medicamentos").rowcount
                elif fonte == "cmed":
                    removidos += conn.execute("DELETE FROM cmed_precos").rowcount
            return removidos

    def status(self) -> dict[str, Any]:
        """Retorna estatísticas resumidas do cache SQLite."""
        with self._conectar() as conn:
            kv_rows = conn.execute(
                "SELECT fonte, COUNT(*) AS qtd, MAX(atualizado_em) AS ultimo FROM cache_kv GROUP BY fonte"
            ).fetchall()
            anvisa_total = conn.execute("SELECT COUNT(*) FROM anvisa_medicamentos").fetchone()[0]
            cmed_total = conn.execute("SELECT COUNT(*) FROM cmed_precos").fetchone()[0]
        return {
            "arquivo": str(self.caminho),
            "tamanho_bytes": self.caminho.stat().st_size if self.caminho.exists() else 0,
            "anvisa_registros": anvisa_total,
            "cmed_registros": cmed_total,
            "fontes": [
                {"fonte": r["fonte"], "entradas": r["qtd"], "atualizado_em": r["ultimo"]}
                for r in kv_rows
            ],
        }


def requisitar_bytes(
    url: str,
    *,
    metodo: str = "GET",
    dados: bytes | None = None,
    cabecalhos: dict[str, str] | None = None,
    timeout: float = 25.0,
    max_tentativas: int = 3,
    backoff_base: float = 1.5,
    opener: urllib.request.OpenerDirector | None = None,
) -> bytes:
    """Executa requisição HTTP com novas tentativas e backoff exponencial."""
    headers = {"User-Agent": "Chaos-TriagemSaude/1.0"}
    if cabecalhos:
        headers.update(cabecalhos)

    ultimo_erro: Exception | None = None
    ctx = ssl.create_default_context()

    for tentativa in range(1, max(1, max_tentativas) + 1):
        req = urllib.request.Request(url, data=dados, headers=headers, method=metodo)
        try:
            if opener is not None:
                with opener.open(req, timeout=timeout) as resp:
                    return resp.read()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
                return resp.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            ultimo_erro = exc
            # Não insiste em 404/403 definitivo
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (400, 401, 403, 404):
                raise
            if tentativa < max_tentativas:
                espera = backoff_base * (2 ** (tentativa - 1))
                time.sleep(espera)

    assert ultimo_erro is not None
    raise ultimo_erro
