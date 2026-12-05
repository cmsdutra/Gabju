"""Conector da Pesquisa Pública do e-NatJus (CNJ / `pje.jus.br/e-natjus/`)."""

from __future__ import annotations

import datetime as dt
import http.cookiejar
import json
import re
import ssl
import time
import urllib.parse
import urllib.request
from typing import Any, Callable

from saude.cache import CacheTriagem, requisitar_bytes
from saude.normalizacao import (
    cid_categoria,
    corresponde_medicamento,
    normalizar_cid,
    normalizar_medicamento,
    normalizar_texto,
)

# Assinatura de cliente injetável para testes unitários: (url, metodo, dados_bytes) -> bytes
ClienteHttp = Callable[[str, str, bytes | None], bytes]

_RE_TOKEN = re.compile(r'name=["\']token["\']\s+id=["\']token["\']\s+value=["\']([^"\']+)["\']')


def _parsear_data_br(texto: str | None) -> dt.date | None:
    """Converte 'DD/MM/AAAA' em `datetime.date`."""
    if not texto:
        return None
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})", texto.strip())
    if not m:
        return None
    try:
        return dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    except ValueError:
        return None


def _criar_cliente_sessao(cfg_http: dict[str, Any], referer: str) -> ClienteHttp:
    """Cria função HTTP com CookieJar compartilhado para a sessão do e-NatJus."""
    ctx = ssl.create_default_context()
    cj = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(cj),
        urllib.request.HTTPSHandler(context=ctx),
    )
    cabecalhos_base = {
        "User-Agent": cfg_http["user_agent"],
        "X-Requested-With": "XMLHttpRequest",
        "Referer": referer,
    }
    timeout = float(cfg_http["timeout_segundos"])
    max_tent = int(cfg_http["max_tentativas"])
    backoff = float(cfg_http["backoff_base_segundos"])

    def _chamar(url: str, metodo: str = "GET", dados: bytes | None = None) -> bytes:
        return requisitar_bytes(
            url,
            metodo=metodo,
            dados=dados,
            cabecalhos=cabecalhos_base,
            timeout=timeout,
            max_tentativas=max_tent,
            backoff_base=backoff,
            opener=opener,
        )

    return _chamar


def _extrair_resultados_autocomplete(bruto: bytes) -> list[str]:
    """Lê a resposta JSON de `api/buscar/*` do e-NatJus e devolve lista de textos."""
    parsed = json.loads(bruto.decode("utf-8", errors="replace"))
    itens = parsed.get("results", parsed) if isinstance(parsed, dict) else parsed
    saida: list[str] = []
    if isinstance(itens, list):
        for it in itens:
            if isinstance(it, str) and it.strip():
                saida.append(it.strip())
            elif isinstance(it, dict):
                val = str(it.get("text") or it.get("id") or "").strip()
                if val:
                    saida.append(val)
    return saida


def _escolher_melhor_termo(consulta: str, opcoes: list[str]) -> str | None:
    """Seleciona a opção mais próxima da consulta farmacológica no autocomplete."""
    melhor: tuple[float, str] | None = None
    for op in opcoes:
        ok, score, _tp = corresponde_medicamento(consulta, op, limiar_aproximado=0.72)
        if ok and (melhor is None or score > melhor[0]):
            melhor = (score, op)
    if melhor is not None:
        return melhor[1]
    return opcoes[0] if opcoes else None


def _montar_parametros_listar(
    token: str,
    *,
    dcb: str = "",
    comercial: str = "",
    cid_valor: str = "",
    conclusao: str = "",
    pagina: int = 1,
) -> str:
    """Serializa todos os campos do formulário `frmPesquisa` do e-NatJus."""
    return urllib.parse.urlencode(
        {
            "token": token,
            "txtCid": cid_valor,
            "txtDescAvaliacaoDiagnosticoSemCID": "",
            "selTipoTecnologia": "1",
            "selRegistroAnvisa": "",
            "selSituacaoAnvisa": "",
            "txtDcbComercial": comercial,
            "txtDcb": dcb,
            "txtProcedimento": "",
            "txtProduto": "",
            "selDisponivelSus": "",
            "selTabelaTecnologia": "",
            "selOncologico": "",
            "selConclusao": conclusao,
            "selEvidenciaCientifica": "",
            "txtNatResponsavel": "",
            "pagina": pagina,
        }
    )


def _coletar_notas_por_conclusao(
    cliente: ClienteHttp,
    url_listar: str,
    token: str,
    *,
    dcb: str,
    comercial: str,
    cid_valor: str,
    conclusao_codigo: str,
    conclusao_rotulo: str,
    max_paginas: int,
    intervalo: float,
    url_nota_template: str,
) -> tuple[int, list[dict[str, Any]]]:
    """Consulta páginas de `api/pesquisaPublica/listar` para um filtro de conclusão."""
    notas: list[dict[str, Any]] = []
    total_reportado = 0

    for pagina in range(1, max(1, max_paginas) + 1):
        if intervalo > 0:
            time.sleep(intervalo)
        qs = _montar_parametros_listar(
            token,
            dcb=dcb,
            comercial=comercial,
            cid_valor=cid_valor,
            conclusao=conclusao_codigo,
            pagina=pagina,
        )
        bruto = cliente(f"{url_listar}?{qs}", "POST", b"")
        parsed = json.loads(bruto.decode("utf-8", errors="replace"))
        if parsed.get("error"):
            raise RuntimeError(str(parsed.get("message") or "Erro retornado pelo e-NatJus"))

        total_reportado = int(parsed.get("recordsTotal") or 0)
        paginas_total = int(parsed.get("paginasTotal") or 1)
        for item in parsed.get("data") or []:
            nt_id = item.get("idNotaTecnica") or item.get("id")
            notas.append(
                {
                    "id": nt_id,
                    "data": str(item.get("horaCriado") or ""),
                    "natjus": str(item.get("natResponsavel") or ""),
                    "cid": str(item.get("cid") or ""),
                    "tecnologia": str(item.get("tecnologia") or "Medicamento"),
                    "status": str(item.get("status") or ""),
                    "conclusao": conclusao_rotulo,
                    "link": url_nota_template.format(id=nt_id) if nt_id else "",
                }
            )
        if pagina >= paginas_total or not parsed.get("data"):
            break

    return total_reportado, notas


def consultar_enatjus(
    medicamento: str,
    config: dict[str, Any],
    cache: CacheTriagem,
    *,
    cid: str | None = None,
    termos_alternativos: list[str] | None = None,
    ignorar_cache: bool = False,
    cliente: ClienteHttp | None = None,
    data_referencia: dt.date | None = None,
) -> dict[str, Any]:
    """Consulta Notas Técnicas públicas no e-NatJus (CNJ) dos últimos 24 meses.

    Cache SQLite de 6 h por par `(medicamento_norm, cid_norm)`.
    """
    cfg_nat = config["fontes"]["enatjus"]
    cfg_http = config["http"]
    ttl_horas = float(config["cache"]["ttl_horas"]["enatjus"])
    intervalo = 0.0 if cliente is not None else float(cfg_http.get("intervalo_enatjus_segundos", 0.6))
    janela_meses = int(cfg_nat.get("janela_meses", 24))
    max_paginas = int(cfg_nat.get("max_paginas_por_conclusao", 2))
    limite_exibicao = int(cfg_nat.get("limite_exibicao", 20))

    med_norm = normalizar_medicamento(medicamento) or normalizar_texto(medicamento)
    cid_norm = normalizar_cid(cid)
    chave_cache = f"{med_norm}|{cid_norm or '*'}"

    if not ignorar_cache:
        dados_cache, ts_cache = cache.obter_kv("enatjus", chave_cache, ttl_horas)
        if dados_cache is not None:
            copia = dict(dados_cache)
            copia["do_cache"] = True
            copia["atualizado_em"] = ts_cache
            return copia

    http_fn = cliente if cliente is not None else _criar_cliente_sessao(cfg_http, cfg_nat["url_pesquisa"])
    alertas: list[str] = []

    try:
        # 1. Obtém sessão e token CSRF/pesquisa
        html = http_fn(cfg_nat["url_pesquisa"], "GET", None).decode("utf-8", errors="replace")
        m_token = _RE_TOKEN.search(html)
        if not m_token:
            raise RuntimeError("Token da pesquisa pública do e-NatJus não encontrado na página.")
        token = m_token.group(1)

        # 2. Resolve DCB (princípio ativo) ou nome comercial
        dcb_oficial = ""
        comercial_oficial = ""
        candidatos_busca = [medicamento]
        if termos_alternativos:
            for t in termos_alternativos:
                if t and t not in candidatos_busca:
                    candidatos_busca.append(t)

        for termo in candidatos_busca:
            termo_limpo = normalizar_medicamento(termo) or termo.strip()
            if len(termo_limpo) < 3:
                continue
            if intervalo > 0:
                time.sleep(intervalo)
            corpo = urllib.parse.urlencode({"token": token, "term": termo_limpo}).encode("utf-8")
            opcoes = _extrair_resultados_autocomplete(http_fn(cfg_nat["url_buscar_principio"], "POST", corpo))
            if opcoes:
                dcb_oficial = _escolher_melhor_termo(termo, opcoes) or ""
                if dcb_oficial:
                    break

        if not dcb_oficial:
            for termo in candidatos_busca:
                termo_limpo = termo.strip()
                if len(termo_limpo) < 3:
                    continue
                if intervalo > 0:
                    time.sleep(intervalo)
                corpo = urllib.parse.urlencode({"token": token, "term": termo_limpo}).encode("utf-8")
                opcoes = _extrair_resultados_autocomplete(http_fn(cfg_nat["url_buscar_comercial"], "POST", corpo))
                if opcoes:
                    comercial_oficial = _escolher_melhor_termo(termo, opcoes) or ""
                    if comercial_oficial:
                        break

        if not dcb_oficial and not comercial_oficial:
            resultado_vazio = {
                "ok": True,
                "fonte": "e-NatJus",
                "do_cache": False,
                "atualizado_em": None,
                "erro": None,
                "alertas": [
                    f"e-NatJus: nenhum medicamento encontrado no catálogo para '{medicamento}'. "
                    f"Conferir manualmente em {cfg_nat['url_pesquisa']}."
                ],
                "termo_resolvido": None,
                "cid_resolvido": None,
                "total_geral": 0,
                "total_favoraveis": 0,
                "total_desfavoraveis": 0,
                "notas": [],
                "janela_meses": janela_meses,
                "portal": cfg_nat["url_pesquisa"],
            }
            ts = cache.salvar_kv("enatjus", chave_cache, resultado_vazio)
            resultado_vazio["atualizado_em"] = ts
            return resultado_vazio

        # 3. Resolve CID se informado
        cid_oficial = ""
        if cid_norm:
            if intervalo > 0:
                time.sleep(intervalo)
            corpo_cid = urllib.parse.urlencode({"token": token, "term": cid_norm}).encode("utf-8")
            opcoes_cid = _extrair_resultados_autocomplete(http_fn(cfg_nat["url_buscar_cid"], "POST", corpo_cid))
            if not opcoes_cid and cid_categoria(cid_norm) != cid_norm:
                corpo_cid = urllib.parse.urlencode({"token": token, "term": cid_categoria(cid_norm) or ""}).encode("utf-8")
                opcoes_cid = _extrair_resultados_autocomplete(http_fn(cfg_nat["url_buscar_cid"], "POST", corpo_cid))
            if opcoes_cid:
                cid_oficial = opcoes_cid[0]
            else:
                alertas.append(f"e-NatJus: CID '{cid_norm}' não localizado no autocomplete; busca feita sem filtro de CID.")

        # 4. Consulta separadamente Favoráveis (F) e Não favoráveis (N) para obter tendência exata
        todas_notas: list[dict[str, Any]] = []
        total_fav = 0
        total_desf = 0
        falhou_conclusao = False

        try:
            total_fav, notas_fav = _coletar_notas_por_conclusao(
                http_fn,
                cfg_nat["url_listar"],
                token,
                dcb=dcb_oficial,
                comercial=comercial_oficial,
                cid_valor=cid_oficial,
                conclusao_codigo="F",
                conclusao_rotulo="Favorável",
                max_paginas=max_paginas,
                intervalo=intervalo,
                url_nota_template=cfg_nat["url_nota_template"],
            )
            total_desf, notas_desf = _coletar_notas_por_conclusao(
                http_fn,
                cfg_nat["url_listar"],
                token,
                dcb=dcb_oficial,
                comercial=comercial_oficial,
                cid_valor=cid_oficial,
                conclusao_codigo="N",
                conclusao_rotulo="Não favorável",
                max_paginas=max_paginas,
                intervalo=intervalo,
                url_nota_template=cfg_nat["url_nota_template"],
            )
            todas_notas = notas_fav + notas_desf
            total_geral = total_fav + total_desf
        except Exception as exc_concl:
            # Fallback sem filtro de conclusão (evita perda total quando o servidor está lento em consultas grandes)
            falhou_conclusao = True
            alertas.append(
                f"e-NatJus: filtro por conclusão (Favorável/Não favorável) excedeu o limite ({exc_concl}); "
                "realizada consulta geral sem detalhamento da conclusão."
            )
            total_geral, todas_notas = _coletar_notas_por_conclusao(
                http_fn,
                cfg_nat["url_listar"],
                token,
                dcb=dcb_oficial,
                comercial=comercial_oficial,
                cid_valor=cid_oficial,
                conclusao_codigo="",
                conclusao_rotulo="Não detalhada",
                max_paginas=1,
                intervalo=intervalo,
                url_nota_template=cfg_nat["url_nota_template"],
            )

        # 5. Filtra pelos últimos `janela_meses` (padrão 24 meses) e ordena da mais recente para a mais antiga
        hoje = data_referencia or dt.date.today()
        corte = hoje - dt.timedelta(days=int(janela_meses * 30.44))

        vistos_ids: set[Any] = set()
        recentes: list[tuple[dt.date, dict[str, Any]]] = []
        for nt in todas_notas:
            if nt["id"] in vistos_ids:
                continue
            vistos_ids.add(nt["id"])
            data_nt = _parsear_data_br(nt["data"])
            if data_nt is None or data_nt >= corte:
                recentes.append((data_nt or dt.date.min, nt))

        recentes.sort(key=lambda par: par[0], reverse=True)
        notas_filtradas = [nt for _d, nt in recentes[:limite_exibicao]]

        # Contagem na amostra recente (últimos 24 meses)
        recentes_fav = sum(1 for _d, nt in recentes if nt["conclusao"] == "Favorável")
        recentes_desf = sum(1 for _d, nt in recentes if nt["conclusao"] == "Não favorável")

        resultado = {
            "ok": True,
            "fonte": "e-NatJus",
            "do_cache": False,
            "atualizado_em": None,
            "erro": None,
            "alertas": alertas,
            "termo_resolvido": dcb_oficial or comercial_oficial,
            "cid_resolvido": cid_oficial or None,
            "total_geral": total_geral,
            "total_favoraveis": None if falhou_conclusao else total_fav,
            "total_desfavoraveis": None if falhou_conclusao else total_desf,
            "recentes_total": len(recentes),
            "recentes_favoraveis": None if falhou_conclusao else recentes_fav,
            "recentes_desfavoraveis": None if falhou_conclusao else recentes_desf,
            "notas": notas_filtradas,
            "janela_meses": janela_meses,
            "portal": cfg_nat["url_pesquisa"],
        }
        ts = cache.salvar_kv("enatjus", chave_cache, resultado)
        resultado["atualizado_em"] = ts
        return resultado

    except Exception as exc:
        # Fallback para cache expirado
        expirado, ts_exp = cache.obter_kv("enatjus", chave_cache, ttl_horas=10**6)
        if expirado is not None:
            copia = dict(expirado)
            copia["do_cache"] = True
            copia["atualizado_em"] = ts_exp
            copia["alertas"] = list(copia.get("alertas") or []) + [
                f"e-NatJus indisponível ({exc}); usados dados em cache expirado."
            ]
            return copia

        return {
            "ok": False,
            "fonte": "e-NatJus",
            "do_cache": False,
            "atualizado_em": None,
            "erro": f"Falha na consulta ao e-NatJus: {exc}",
            "alertas": [
                f"Fonte e-NatJus indisponível ({exc}). Conferir manualmente em {cfg_nat['url_pesquisa']}."
            ],
            "termo_resolvido": None,
            "cid_resolvido": None,
            "total_geral": 0,
            "total_favoraveis": None,
            "total_desfavoraveis": None,
            "recentes_total": 0,
            "recentes_favoraveis": None,
            "recentes_desfavoraveis": None,
            "notas": [],
            "janela_meses": janela_meses,
            "portal": cfg_nat["url_pesquisa"],
        }
