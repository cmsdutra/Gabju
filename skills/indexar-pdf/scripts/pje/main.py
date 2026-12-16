"""
Extrator PJE — pipeline completo (`executar_pipeline`).

Uso, a partir da raiz do cofre (Python da venv):
    .venv/bin/python scripts/ pje extrair <pdf> --output <pasta_da_tarefa>/raw

Para cada execução, cria uma subpasta isolada dentro de <pasta_base>:
    <pasta_base>/<numero_processo>_<YYYYMMDD_HHMMSS>/
        index.json
        texts/<num>.txt ...
        ocr_raw/, vision_pending/, ocr_autocheck.json (quando há OCR)
        logs/extrator_pje_<YYYYMMDD_HHMMSS>.log

Sem --output, a pasta é criada no diretório de trabalho atual. Múltiplos PDFs
nunca se sobrepõem: cada execução gera sua própria subpasta.

Erros (arquivo ausente, nenhuma peça identificada) viram exceções; o comando de
terminal (`comandos.py`) os traduz para mensagem e código de saída 1.
"""

import json
import logging
import time
from datetime import datetime
from pathlib import Path

import pymupdf as fitz  # PyMuPDF


from pje.logger import close_file_logging, configure_file_logging, get_logger
from pje.phases.phase0_index import gerar as gerar_indice
from pje.phases.phase1_mapping import executar as mapear
from pje.phases.phase3_extract import extrair_peca, restaurar_reserva_nativa
from pje.phases.phase4_ocr import processar_peca_ocr
from pje.phases.phase5_persist import gravar_peca


def _numero_processo(pdf_path: Path) -> str:
    """
    Extrai o número do processo dos metadados do PDF.
    Fallback: usa o nome do arquivo sem extensão.
    """
    try:
        doc = fitz.open(str(pdf_path))
        titulo = doc.metadata.get("title", "") or ""
        doc.close()
        if "PROCESSO:" in titulo:
            parte = titulo.split("PROCESSO:")[-1].strip()
            return parte.split()[0].replace("/", "-")
    except Exception:
        pass
    return pdf_path.stem


def _criar_output_dir(base: Path, numero: str, timestamp: str) -> Path:
    """
    Cria e retorna a pasta de saída isolada para esta extração.

    Se a pasta já existir (duas execuções do mesmo processo no mesmo segundo),
    acrescenta sufixo _2, _3, ... em vez de misturar as saídas e o log.
    """
    base.mkdir(parents=True, exist_ok=True)
    nome = f"{numero}_{timestamp}"
    n = 1
    while True:
        output_dir = base / (nome if n == 1 else f"{nome}_{n}")
        try:
            output_dir.mkdir()
            return output_dir
        except FileExistsError:
            n += 1


def _renderizar_pendencias_visao(
    num: str,
    doc: fitz.Document,
    diagnostico: dict,
    output_dir: Path,
    pagina_inicial_absoluta: int = 0,
) -> None:
    """
    Renderiza páginas com OCR pendente para leitura posterior pelo agente.
    Não chama API multimodal; apenas grava PNGs e registra caminhos no diagnóstico.
    """
    paginas = diagnostico.get("paginas", [])
    pendentes = [item for item in paginas if item.get("status") == "pendente"]
    if not pendentes:
        return

    vision_dir = output_dir / "vision_pending"
    vision_dir.mkdir(parents=True, exist_ok=True)
    matrix = fitz.Matrix(2, 2)

    for item in pendentes:
        pagina_relativa = item.get("pagina")
        if not isinstance(pagina_relativa, int):
            continue
        idx = pagina_inicial_absoluta + pagina_relativa - 1
        if idx < 0 or idx >= doc.page_count:
            continue
        destino = vision_dir / f"{num}_p{pagina_relativa:03d}.png"
        pix = doc[idx].get_pixmap(matrix=matrix, alpha=False)
        pix.save(str(destino))
        try:
            item["imagem_visao"] = str(destino.relative_to(output_dir))
        except ValueError:
            item["imagem_visao"] = str(destino)


def _paginas_com_motivo(resultado_fase3: dict, motivo: str) -> list[int]:
    """Retorna índices 0-based das páginas da peça marcadas com o motivo dado."""
    paginas = []
    for item in resultado_fase3.get("diagnostico_paginas", []):
        if motivo in (item.get("motivos") or []):
            pagina_relativa = item.get("pagina")
            if isinstance(pagina_relativa, int):
                paginas.append(pagina_relativa - 1)
    return paginas


def _diagnostico_visao_manuscrito(paginas: list[int]) -> dict:
    """Cria diagnóstico para páginas que devem ir direto para visão do agente."""
    itens = [
        {
            "pagina": idx + 1,
            "status": "pendente",
            "rota": "visao",
            "origem": "triagem_nativa",
            "motivos": ["manuscrito_detectado"],
            "estrategia": None,
            "qualidade": {},
            "erro": None,
            "tentativas": 0,
        }
        for idx in paginas
    ]
    return {
        "status": "pendente" if itens else "nao_necessario",
        "pendentes": len(itens),
        "paginas": itens,
    }


def _mesclar_diagnosticos(*diagnosticos: dict) -> dict:
    """Combina diagnósticos de OCR e visão preservando a ordem das páginas."""
    paginas = []
    for diagnostico in diagnosticos:
        paginas.extend(diagnostico.get("paginas", []))

    paginas = sorted(paginas, key=lambda item: item.get("pagina") or 0)
    pendentes = sum(1 for item in paginas if item.get("status") == "pendente")
    return {
        "status": "pendente" if pendentes else "resolvido",
        "pendentes": pendentes,
        "paginas": paginas,
    }


def executar_pipeline(pdf_path: str | Path, output_base: str | Path | None = None) -> dict:
    """
    Executa o pipeline completo sobre um PDF do PJe (ver `_executar_pipeline`).

    O log de arquivo aberto pela execução é fechado ao fim, mesmo com erro.
    Antes, cada PDF de um lote deixava um handler no logger raiz: os logs dos
    PDFs anteriores recebiam as mensagens dos seguintes e, no Windows, o arquivo
    ficava preso (a pasta de saída não podia ser apagada).
    """
    handlers_antes = set(logging.getLogger().handlers)
    try:
        return _executar_pipeline(pdf_path, output_base)
    finally:
        close_file_logging(handlers_antes)


def _executar_pipeline(pdf_path: str | Path, output_base: str | Path | None = None) -> dict:
    """
    Executa o pipeline completo sobre um PDF do PJe.

    Parâmetros
    ----------
    pdf_path     : caminho para o PDF
    output_base  : pasta base onde a subpasta de saída será criada.
                   Se None, usa o diretório de trabalho atual.

    Retorno
    -------
    dict com output_dir, index_path, pecas_processadas, falhas, duracao_segundos
    """
    pdf_path = Path(pdf_path).resolve()
    if not pdf_path.exists():
        raise FileNotFoundError(f"Arquivo não encontrado: {pdf_path}")

    base = Path(output_base).resolve() if output_base else Path.cwd()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    numero = _numero_processo(pdf_path)
    output_dir = _criar_output_dir(base, numero, timestamp)
    texts_dir = output_dir / "texts"
    ocr_raw_dir = output_dir / "ocr_raw"
    log_dir = output_dir / "logs"

    # Configurar log de arquivo antes de qualquer log de fase
    log_file = configure_file_logging(log_dir)
    log = get_logger("main")

    inicio = time.time()
    log.info("=" * 60)
    log.info("Extrator PJE | Iniciando pipeline")
    log.info("Arquivo : %s", pdf_path.name)
    log.info("Saída   : %s", output_dir)
    log.info("Log     : %s", log_file.name)
    log.info("=" * 60)

    # ── Fase 1: Mapeamento ────────────────────────────────────────
    pecas_meta = mapear(pdf_path)
    if not pecas_meta:
        log.critical("Pipeline abortado: nenhuma peça identificada na Fase 1.")
        raise RuntimeError("Nenhuma peça identificada na Fase 1 (o PDF é uma exportação do PJe?).")

    # Documento só mapeado via varredura OCR (texto nativo não achou nenhum
    # cabeçalho) → fonte com encoding corrompido no PDF inteiro. Força OCR em
    # toda página na Fase 3, sem depender de estatística por página (ver
    # docstring de forcar_ocr em phase3_extract.extrair_peca).
    forcar_ocr_documento = any(
        peca.get("metodo_identificacao") == "varredura_ocr" for peca in pecas_meta.values()
    )
    if forcar_ocr_documento:
        log.warning(
            "Fase 1 | Peças mapeadas via OCR de cabeçalho — texto nativo do "
            "documento não é confiável, Fase 3 forçará OCR em todas as páginas"
        )

    # ── Fases 3, 4, 5: pipeline por peça e intervalo de páginas ──
    resultados_fase3 = {}
    textos_ocr = {}
    diagnosticos_ocr = {}
    arquivos_gravados = {}
    falhas = 0

    with fitz.open(str(pdf_path)) as doc:
        pecas_ordenadas = sorted(pecas_meta.values(), key=lambda p: p["pagina_inicial"])
        for peca in pecas_ordenadas:
            num = peca["num"]
            pagina_inicial = peca["pagina_inicial"]
            pagina_final = peca["pagina_final"]
            res3 = extrair_peca(
                num, doc, pagina_inicial, pagina_final, forcar_ocr=forcar_ocr_documento
            )
            resultados_fase3[num] = res3

            texto_ocr = ""
            textos_ocr_por_pagina = {}
            paginas_visao = _paginas_com_motivo(res3, "manuscrito_detectado")
            paginas_visao_set = set(paginas_visao)
            paginas_tesseract = [
                idx for idx in res3["paginas_ocr"] if idx not in paginas_visao_set
            ]

            for pagina in res3.get("paginas_texto", []):
                if (pagina.get("pagina") - 1) in paginas_visao_set:
                    pagina["fonte"] = "visao_pendente"

            diagnostico_visao = _diagnostico_visao_manuscrito(paginas_visao)
            if paginas_tesseract:
                texto_ocr, diagnostico, textos_ocr_por_pagina = processar_peca_ocr(
                    num,
                    pdf_path,
                    paginas_tesseract,
                    pagina_inicial_absoluta=pagina_inicial,
                    retornar_diagnostico=True,
                    retornar_paginas=True,
                )
                restauradas = restaurar_reserva_nativa(res3, diagnostico, textos_ocr_por_pagina)
                if restauradas:
                    log.info("Peça %s | OCR sem resultado em %s; mantido o texto nativo",
                             num, [i + 1 for i in restauradas])
                textos_ocr[num] = texto_ocr
                ocr_raw_dir.mkdir(parents=True, exist_ok=True)
                (ocr_raw_dir / f"{num}.txt").write_text(texto_ocr, encoding="utf-8")
                diagnosticos_ocr[num] = _mesclar_diagnosticos(diagnostico, diagnostico_visao)
                _renderizar_pendencias_visao(
                    num,
                    doc,
                    diagnosticos_ocr[num],
                    output_dir,
                    pagina_inicial_absoluta=pagina_inicial,
                )
            else:
                diagnosticos_ocr[num] = diagnostico_visao
                _renderizar_pendencias_visao(
                    num,
                    doc,
                    diagnosticos_ocr[num],
                    output_dir,
                    pagina_inicial_absoluta=pagina_inicial,
                )
            diagnosticos_ocr[num]["triagem_nativa"] = res3.get("diagnostico_paginas", [])
            diagnosticos_ocr[num]["paginas_ocr"] = [idx + 1 for idx in paginas_tesseract]
            diagnosticos_ocr[num]["paginas_visao"] = [idx + 1 for idx in paginas_visao]

            path = gravar_peca(
                num,
                res3["texto_nativo"],
                texts_dir,
                texto_ocr,
                paginas_texto=res3["paginas_texto"],
                textos_ocr_por_pagina=textos_ocr_por_pagina,
            )
            arquivos_gravados[num] = path
            if not path:
                falhas += 1

    diagnostico_path = output_dir / "ocr_autocheck.json"
    diagnostico_path.write_text(
        json.dumps(diagnosticos_ocr, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    pendencias_ocr = sum(item.get("pendentes", 0) for item in diagnosticos_ocr.values())
    if pendencias_ocr:
        log.error(
            "Autochecagem OCR | %d página(s) seguem pendentes após tentativas automáticas",
            pendencias_ocr,
        )
    log.info("Autochecagem OCR | Diagnóstico gravado: %s", diagnostico_path.name)

    # ── Fase 0: Índice JSON ───────────────────────────────────────
    index_path = gerar_indice(
        pdf_path,
        pecas_meta,
        arquivos_gravados,
        output_dir,
        diagnosticos_ocr=diagnosticos_ocr,
    )

    duracao = round(time.time() - inicio, 2)
    processadas = len(pecas_meta) - falhas

    log.info("=" * 60)
    log.info("Pipeline concluído em %.2fs", duracao)
    log.info("Peças processadas : %d | Falhas: %d", processadas, falhas)
    log.info("Saída             : %s", output_dir)
    log.info("=" * 60)

    return {
        "output_dir": output_dir,
        "index_path": index_path,
        "pecas_processadas": processadas,
        "falhas": falhas,
        "pendencias_ocr": pendencias_ocr,
        "duracao_segundos": duracao,
    }
