"""Conector do Ministério da Saúde / Conitec: deliberações, PCDTs e RENAME 2024."""

from __future__ import annotations

import io
import json
import re
import zipfile
from typing import Any, Callable

from saude.cache import CacheTriagem, requisitar_bytes
from saude.normalizacao import (
    corresponde_medicamento,
    normalizar_cid,
    normalizar_medicamento,
    normalizar_texto,
)

Fetcher = Callable[[str], bytes]


def _extrair_json_zip(bruto: bytes) -> list[dict[str, Any]]:
    """Extrai a lista de registros de um arquivo `.json.zip` do S3 do Ministério da Saúde."""
    with zipfile.ZipFile(io.BytesIO(bruto)) as zf:
        nomes = [n for n in zf.namelist() if n.lower().endswith(".json")]
        alvo = nomes[0] if nomes else zf.namelist()[0]
        texto = zf.read(alvo).decode("utf-8", errors="replace")
    parsed = json.loads(texto)
    if isinstance(parsed, dict) and isinstance(parsed.get("data"), list):
        return parsed["data"]
    if isinstance(parsed, list):
        return parsed
    return []


def _parsear_rename_pdf(pdf_bytes: bytes) -> list[dict[str, str]]:
    """Extrai medicamentos e componentes do Apêndice B da RENAME 2024 (PDF oficial).

    Usa `pymupdf` (importado sob demanda para manter `CLI` leve no Python do sistema).
    """
    import pymupdf  # importação tardia obrigatória (. __lib/doc/codigo.md)

    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    toc = doc.get_toc()

    # Identifica faixas de páginas dos Anexos I, II, III e V no Apêndice B
    faixas: list[tuple[int, int, str]] = []
    mapa_anexos = [
        ("ANEXO III", "Componente Especializado (CEAF)"),
        ("ANEXO II", "Componente Estratégico (CESAF)"),
        ("ANEXO I", "Componente Básico (CBAF)"),
        ("ANEXO V", "Procedimento Hospitalar"),
    ]
    marcos: list[tuple[int, str]] = []
    for _nivel, titulo, pagina in toc:
        t_up = titulo.upper()
        if any(k in t_up for k in ("ANEXO IV", "LISTA DE INCLUS")):
            marcos.append((pagina, "__FIM__"))
            continue
        for chave, rotulo in mapa_anexos:
            if re.search(rf"\b{re.escape(chave)}\b", t_up):
                marcos.append((pagina, rotulo))
                break

    marcos.sort(key=lambda x: x[0])
    for idx, (pag_ini, rotulo) in enumerate(marcos):
        if rotulo == "__FIM__":
            continue
        pag_fim = marcos[idx + 1][0] - 1 if idx + 1 < len(marcos) else len(doc)
        faixas.append((pag_ini, pag_fim, rotulo))

    itens: list[dict[str, str]] = []
    re_grupo_ceaf = re.compile(r"^(1A|1B|2|3)$")
    re_pcdt = re.compile(r"^(?:PCDT|DDT|Protocolo|Diretriz)\b", re.I)

    for pag_ini, pag_fim, componente in faixas:
        for p in range(max(1, pag_ini), min(len(doc), pag_fim) + 1):
            linhas = [ln.strip() for ln in doc[p - 1].get_text("text").splitlines() if ln.strip()]
            i = 0
            while i < len(linhas):
                ln = linhas[i]
                # Ignora cabeçalhos e numeração de página
                if (
                    ln.startswith("|")
                    or "RELAÇÃO NACIONAL" in ln.upper()
                    or "DENOMINAÇÃO COMUM" in ln.upper()
                    or "CONCENTRAÇÃO" in ln.upper()
                    or "FORMA FARMACÊUTICA" in ln.upper()
                    or "GRUPO DE" in ln.upper()
                    or "DOCUMENTO NORTEADOR" in ln.upper()
                    or "ANEXO " in ln.upper()
                    or len(ln) < 3
                ):
                    i += 1
                    continue

                # Na RENAME, linhas de DCB são nomes em minúsculas sem dígitos no início
                if (
                    ln[0].islower()
                    and not re.match(r"^\d", ln)
                    and not any(
                        ln.lower().startswith(p_ign)
                        for p_ign in (
                            "comprimido",
                            "cápsula",
                            "solução",
                            "suspensão",
                            "pó ",
                            "creme",
                            "pomada",
                            "gel",
                            "xarope",
                            "elixir",
                            "adesivo",
                            "colírio",
                            "spray",
                            "aerossol",
                            "emulsão",
                            "loção",
                            "supositório",
                            "óvulo",
                            "drágea",
                            "granulado",
                            "injetável",
                            "gotas",
                            "frasco",
                            "seringa",
                            "caneta",
                            "ampola",
                            "bisnaga",
                            "envelope",
                            "para ",
                            "de ",
                            "uso ",
                            "oral",
                            "oftálmic",
                            "nasal",
                            "tópic",
                            "vaginal",
                            "retal",
                            "intramuscular",
                            "intravenos",
                            "subcutâne",
                        )
                    )
                ):
                    grupo = ""
                    doc_norteador = ""
                    # Olha janela seguinte para capturar Grupo CEAF e PCDT
                    for j in range(i + 1, min(i + 12, len(linhas))):
                        cand = linhas[j]
                        if not grupo and re_grupo_ceaf.match(cand):
                            grupo = cand
                        elif not doc_norteador and re_pcdt.match(cand):
                            doc_norteador = cand
                            # Continuação de linha do nome do PCDT
                            if j + 1 < len(linhas) and linhas[j + 1][0].isupper() and not re_pcdt.match(linhas[j + 1]):
                                if not re_grupo_ceaf.match(linhas[j + 1]) and not linhas[j + 1].startswith("|"):
                                    doc_norteador = f"{doc_norteador} {linhas[j + 1]}"
                            break
                    itens.append(
                        {
                            "dcb": ln,
                            "componente": componente,
                            "grupo_ceaf": grupo,
                            "documento_norteador": doc_norteador,
                        }
                    )
                i += 1

    # Deduplica preservando ordem (dcb + componente + grupo + doc)
    vistos: set[tuple[str, str, str, str]] = set()
    unicos: list[dict[str, str]] = []
    for it in itens:
        chave = (
            normalizar_medicamento(it["dcb"]),
            it["componente"],
            it["grupo_ceaf"],
            it["documento_norteador"],
        )
        if chave[0] and chave not in vistos:
            vistos.add(chave)
            unicos.append(it)
    return unicos


def _carregar_ou_baixar_json_zip(
    fonte_cache: str,
    url: str,
    ttl_horas: float,
    cfg_http: dict[str, Any],
    cache: CacheTriagem,
    *,
    ignorar_cache: bool,
    fetcher: Fetcher | None,
) -> tuple[list[dict[str, Any]] | None, bool, float | None, str | None]:
    """Carrega dataset `.json.zip` do cache ou baixa do S3 do Ministério da Saúde."""
    if not ignorar_cache:
        dados, ts = cache.obter_kv(fonte_cache, "lista", ttl_horas)
        if dados is not None:
            return dados, True, ts, None

    try:
        bruto = (
            fetcher(url)
            if fetcher is not None
            else requisitar_bytes(
                url,
                cabecalhos={"User-Agent": cfg_http["user_agent"]},
                timeout=float(cfg_http["timeout_segundos"]),
                max_tentativas=int(cfg_http["max_tentativas"]),
                backoff_base=float(cfg_http["backoff_base_segundos"]),
            )
        )
        lista = _extrair_json_zip(bruto)
        ts = cache.salvar_kv(fonte_cache, "lista", lista)
        return lista, False, ts, None
    except Exception as exc:
        # Fallback para cache expirado se existir
        expirado, ts_exp = cache.obter_kv(fonte_cache, "lista", ttl_horas=10**6)
        if expirado is not None:
            return expirado, True, ts_exp, f"Usado cache expirado ({exc})"
        return None, False, None, str(exc)


def _carregar_ou_baixar_rename(
    url: str,
    ttl_horas: float,
    cfg_http: dict[str, Any],
    cache: CacheTriagem,
    *,
    ignorar_cache: bool,
    fetcher: Fetcher | None,
) -> tuple[list[dict[str, str]] | None, bool, float | None, str | None]:
    """Carrega RENAME 2024 do cache ou baixa e extrai do PDF oficial."""
    if not ignorar_cache:
        dados, ts = cache.obter_kv("rename", "lista", ttl_horas)
        if dados is not None:
            return dados, True, ts, None

    try:
        bruto = (
            fetcher(url)
            if fetcher is not None
            else requisitar_bytes(
                url,
                cabecalhos={"User-Agent": cfg_http["user_agent"]},
                timeout=float(cfg_http.get("timeout_download_segundos", 90)),
                max_tentativas=int(cfg_http["max_tentativas"]),
                backoff_base=float(cfg_http["backoff_base_segundos"]),
            )
        )
        lista = _parsear_rename_pdf(bruto)
        ts = cache.salvar_kv("rename", "lista", lista)
        return lista, False, ts, None
    except ImportError:
        return None, False, None, "pymupdf indisponível (execute pela .venv para extrair RENAME PDF)"
    except Exception as exc:
        expirado, ts_exp = cache.obter_kv("rename", "lista", ttl_horas=10**6)
        if expirado is not None:
            return expirado, True, ts_exp, f"Usado cache expirado ({exc})"
        return None, False, None, str(exc)


def _formatar_data_conitec(valor: str | None) -> str:
    """Converte '2025/05/16 00:00:00.000' para '2025-05-16'."""
    if not valor:
        return "—"
    m = re.match(r"^(\d{4})[/-](\d{2})[/-](\d{2})", str(valor).strip())
    if m:
        return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    return str(valor).strip()


def _e_deliberacao_negativa(status: str) -> bool:
    """Identifica se o status da Conitec indica decisão expressa de não incorporação."""
    s = normalizar_texto(status)
    return "nao incorporacao" in s or "nao incorporado" in s or "indeferid" in s


def _e_deliberacao_positiva(status: str) -> bool:
    """Identifica se o status da Conitec indica incorporação no SUS."""
    s = normalizar_texto(status)
    return ("incorporacao" in s or "incorporado" in s) and not _e_deliberacao_negativa(status)


def consultar_conitec(
    medicamento: str,
    config: dict[str, Any],
    cache: CacheTriagem,
    *,
    cid: str | None = None,
    termos_alternativos: list[str] | None = None,
    ignorar_cache: bool = False,
    fetcher: Fetcher | None = None,
) -> dict[str, Any]:
    """Consulta deliberações da Conitec, PCDTs vigentes e RENAME 2024."""
    cfg_conitec = config["fontes"]["conitec"]
    cfg_http = config["http"]
    ttls = config["cache"]["ttl_horas"]
    alertas: list[str] = []

    termos_busca = [medicamento]
    if termos_alternativos:
        for t in termos_alternativos:
            if t and normalizar_medicamento(t) not in [normalizar_medicamento(x) for x in termos_busca]:
                termos_busca.append(t)

    # 1. Deliberações Conitec
    demandas_raw, cache_dem, ts_dem, erro_dem = _carregar_ou_baixar_json_zip(
        "conitec",
        cfg_conitec["url_demandas_json_zip"],
        float(ttls["conitec"]),
        cfg_http,
        cache,
        ignorar_cache=ignorar_cache,
        fetcher=fetcher,
    )
    if erro_dem:
        alertas.append(f"Conitec (demandas): {erro_dem}")

    # 2. PCDTs
    pcdts_raw, cache_pcdt, _ts_pcdt, erro_pcdt = _carregar_ou_baixar_json_zip(
        "pcdt",
        cfg_conitec["url_pcdt_json_zip"],
        float(ttls["pcdt"]),
        cfg_http,
        cache,
        ignorar_cache=ignorar_cache,
        fetcher=fetcher,
    )
    if erro_pcdt:
        alertas.append(f"Conitec (PCDT): {erro_pcdt}")

    # 3. RENAME 2024
    rename_raw, cache_ren, _ts_ren, erro_ren = _carregar_ou_baixar_rename(
        cfg_conitec["url_rename_pdf"],
        float(ttls.get("rename", 168)),
        cfg_http,
        cache,
        ignorar_cache=ignorar_cache,
        fetcher=fetcher,
    )
    if erro_ren:
        alertas.append(f"RENAME 2024: {erro_ren}")

    if demandas_raw is None and pcdts_raw is None and rename_raw is None:
        return {
            "ok": False,
            "fonte": "Conitec/MS",
            "do_cache": False,
            "atualizado_em": None,
            "erro": "Todas as subfontes Conitec/PCDT/RENAME falharam.",
            "alertas": alertas,
            "deliberacoes": [],
            "tem_negativa_expressa": False,
            "tem_incorporacao": False,
            "rename": [],
            "pcdts_relacionados": [],
            "portal": cfg_conitec["portal_recomendacoes"],
        }

    # Filtrar deliberações da Conitec
    deliberacoes: list[dict[str, Any]] = []
    for row in demandas_raw or []:
        nome_tec = str(row.get("nome_tecnologia") or "")
        melhor_score = 0.0
        melhor_tipo = "nenhuma"
        for termo in termos_busca:
            ok, sc, tp = corresponde_medicamento(termo, nome_tec)
            if ok and sc > melhor_score:
                melhor_score = sc
                melhor_tipo = tp
        if melhor_score == 0.0:
            continue

        status_str = str(row.get("status") or "")
        deliberacoes.append(
            {
                "nome_tecnologia": nome_tec,
                "tipo_tecnologia": str(row.get("tipo_tecnologia") or ""),
                "motivo_solicitacao": str(row.get("motivo_solicitacao") or ""),
                "indicacao": str(row.get("indicacao") or ""),
                "tema_saude": str(row.get("tema_saude") or ""),
                "demandante": str(row.get("demandante") or ""),
                "data_protocolo": _formatar_data_conitec(row.get("data_protocolo")),
                "data_decisao": _formatar_data_conitec(row.get("data_decisao")),
                "status": status_str,
                "negativa_expressa": _e_deliberacao_negativa(status_str),
                "incorporada": _e_deliberacao_positiva(status_str),
                "score": melhor_score,
                "correspondencia": melhor_tipo,
                "link": cfg_conitec["portal_recomendacoes"],
            }
        )

    deliberacoes.sort(key=lambda d: (d["data_decisao"] if d["data_decisao"] != "—" else d["data_protocolo"]), reverse=True)

    # Filtrar RENAME 2024
    rename_matches: list[dict[str, str]] = []
    for item in rename_raw or []:
        dcb = item.get("dcb") or ""
        for termo in termos_busca:
            ok, _sc, _tp = corresponde_medicamento(termo, dcb)
            if ok:
                rename_matches.append(item)
                break

    # Cruzar PCDTs relacionados (via documento_norteador da RENAME + tema_saude/indicação das deliberações + CID)
    pcdts_relacionados: list[dict[str, str]] = []
    nomes_pcdt_vistos: set[str] = set()

    # Primeiro: documentos norteadores diretos vindos da RENAME CEAF
    for r_item in rename_matches:
        doc_n = (r_item.get("documento_norteador") or "").strip()
        if doc_n:
            chave_n = normalizar_texto(doc_n)
            if chave_n not in nomes_pcdt_vistos:
                nomes_pcdt_vistos.add(chave_n)
                pcdts_relacionados.append(
                    {"tipo": "PCDT/RENAME", "nome": doc_n, "status": "Vinculado na RENAME 2024"}
                )

    # Segundo: PCDTs do dataset oficial que casam com tema_saude/indicação ou CID
    cid_norm = normalizar_cid(cid)
    palavras_tema: set[str] = set()
    for d in deliberacoes:
        for campo in (d["tema_saude"], d["indicacao"]):
            for pal in normalizar_texto(campo).split():
                if len(pal) >= 5 and pal not in ("tratamento", "pacientes", "adultos", "doenca", "sindrome", "grave", "moderada", "inicial", "combinacao"):
                    palavras_tema.add(pal)

    for p_item in pcdts_raw or []:
        nome_p = str(p_item.get("nome") or "")
        nome_p_norm = normalizar_texto(nome_p)
        if not nome_p_norm or nome_p_norm in nomes_pcdt_vistos:
            continue
        casou_pcdt = False
        if cid_norm and cid_norm.lower() in nome_p_norm:
            casou_pcdt = True
        elif palavras_tema:
            # Exige ao menos 1 palavra significativa do nome do PCDT presente nos temas/indicações
            tokens_p = [w for w in nome_p_norm.split() if len(w) >= 5 and w not in ("doenca", "sindrome", "cronica", "aguda", "infantil", "adulto")]
            if tokens_p and any(tok in palavras_tema for tok in tokens_p):
                casou_pcdt = True
        if casou_pcdt:
            nomes_pcdt_vistos.add(nome_p_norm)
            pcdts_relacionados.append(
                {
                    "tipo": str(p_item.get("tipo") or "PCDT"),
                    "nome": nome_p,
                    "status": str(p_item.get("status") or ""),
                }
            )

    tem_negativa = any(d["negativa_expressa"] for d in deliberacoes)
    tem_incorporacao = any(d["incorporada"] for d in deliberacoes) or bool(rename_matches)

    if cid_norm:
        alertas.append(
            f"PCDT × CID ({cid_norm}): a base aberta da Conitec não indexa códigos CID-10 diretamente; "
            f"conferir cobertura exata do CID em {cfg_conitec['portal_pcdt']}."
        )

    return {
        "ok": True,
        "fonte": "Conitec/MS",
        "do_cache": bool(cache_dem and cache_pcdt and cache_ren),
        "atualizado_em": ts_dem,
        "erro": None,
        "alertas": alertas,
        "deliberacoes": deliberacoes,
        "tem_negativa_expressa": tem_negativa,
        "tem_incorporacao": tem_incorporacao,
        "rename": rename_matches,
        "pcdts_relacionados": pcdts_relacionados[:15],
        "portal": cfg_conitec["portal_recomendacoes"],
        "portal_pcdt": cfg_conitec["portal_pcdt"],
    }
