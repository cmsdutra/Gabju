"""
Fase 4 — Reconhecimento Óptico de Caracteres (OCR)

Processa as páginas marcadas pela Fase 3 como digitalizadas, pelo módulo
comum de OCR do cofre (`chaos.pdf`): cada página é endireitada (OSD do
Tesseract), lida com a cascata de estratégias abaixo e avaliada (volume,
legibilidade e confiança média do Tesseract). A primeira estratégia aprovada
vence; nenhuma aprovada → página "pendente", com a melhor tentativa.

Por que a confiança entrou na avaliação: antes, página escaneada de lado ou
foto sem texto saía "resolvida" com texto lixo, porque a avaliação só contava
caracteres (base de comparação de 2026-11-20, plano "Módulo Comum de OCR").

Páginas são processadas em paralelo (threads; o trabalho pesado é o processo
externo do Tesseract). Retorno: texto por página, na ordem, e o diagnóstico
da autochecagem. O texto é depois mesclado com o texto nativo pela Fase 5.
"""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from pdf_ocr import Estrategia, TesseractIndisponivel, ocr_pagina
from pdf_ocr import tesseract
from pje.config import (
    OCR_PREPROCESSING_MODES,
    OCR_RETRY_DPI_VALUES,
    OCR_TESSERACT_PSM_VALUES,
    TESSERACT_LANG,
)
from pje.logger import get_logger

log = get_logger(__name__)

#: Cascata: DPI × pré-processamento × modo de segmentação (ordem de config.py).
ESTRATEGIAS = tuple(
    Estrategia(dpi, modo, psm)
    for dpi in OCR_RETRY_DPI_VALUES
    for modo in OCR_PREPROCESSING_MODES
    for psm in OCR_TESSERACT_PSM_VALUES
)


def _pendente_por_erro(idx: int, erro: str) -> tuple[str, dict]:
    """Página que nem chegou a ser lida (Tesseract ausente, falha de execução)."""
    texto = f"[ERRO OCR pág {idx+1}: {erro}]"
    diagnostico = {"pagina": idx + 1, "status": "pendente", "estrategia": None,
                   "qualidade": {}, "erro": erro, "tentativas": 0}
    return texto, diagnostico


def _ocr_pagina(pdf_path: str, idx: int, pagina_absoluta: int) -> tuple[int, str, dict]:
    """OCR de uma página da peça (`idx` relativo à peça, 0-based) → (idx, texto, diagnóstico)."""
    try:
        r = ocr_pagina(pdf_path, pagina_absoluta, idioma=TESSERACT_LANG, estrategias=ESTRATEGIAS)
    except Exception as exc:  # noqa: BLE001 — falha numa página não derruba a peça
        return (idx, *_pendente_por_erro(idx, f"{type(exc).__name__}: {exc}"))

    diagnostico = {
        "pagina": idx + 1,
        "status": "resolvido" if r.aprovado else "pendente",
        "estrategia": asdict(r.estrategia),
        "qualidade": r.qualidade.como_dict(),
        "tentativas": r.tentativas,
        "angulo": r.angulo,
        "metodo_angulo": r.metodo_angulo,
        "desistiu": r.desistiu,  # True = sem texto reconhecível: cascata interrompida cedo
    }
    if r.aprovado:
        return idx, r.texto, diagnostico

    diagnostico["erro"] = None
    if r.texto.strip():
        motivos = ", ".join(r.qualidade.motivos) or "qualidade_insuficiente"
        texto = (f"[ALERTA OCR pág {idx+1}: autochecagem não aprovou o texto; "
                 f"motivos={motivos}]\n{r.texto}")
    else:
        texto = f"[ERRO OCR pág {idx+1}: nenhuma tentativa gerou texto aproveitável]"
    return idx, texto, diagnostico


def processar_peca_ocr(
    num: str,
    pdf_path: str | Path,
    paginas_ocr: list[int],
    *,
    pagina_inicial_absoluta: int = 0,
    retornar_diagnostico: bool = False,
    retornar_paginas: bool = False,
) -> str | tuple[str, dict] | tuple[str, dict, dict[int, str]]:
    """
    Aplica OCR nas páginas indicadas de uma peça.

    `paginas_ocr` são índices 0-based relativos à peça; `pagina_inicial_absoluta`
    é o índice 0-based da 1ª página da peça no PDF.

    Retorna o texto concatenado das páginas OCR, na ordem original.
    Quando solicitado, retorna também o diagnóstico da autochecagem e o texto por página.
    """
    if not paginas_ocr:
        vazio = {"paginas": [], "status": "nao_necessario", "pendentes": 0}
        if retornar_diagnostico and retornar_paginas:
            return "", vazio, {}
        return ("", vazio) if retornar_diagnostico else ""

    log.info("Fase 4 | Peça %s | OCR em %d página(s): %s", num, len(paginas_ocr), [p + 1 for p in paginas_ocr])

    pdf_arg = str(Path(pdf_path).resolve())
    try:
        tesseract.exigir(TESSERACT_LANG)
        indisponivel = None
    except TesseractIndisponivel as exc:
        indisponivel = str(exc)
        log.error("Fase 4 | Peça %s | OCR indisponível: %s", num, indisponivel)

    if indisponivel:
        resultados = [(idx, *_pendente_por_erro(idx, indisponivel)) for idx in paginas_ocr]
    else:
        workers = min(len(paginas_ocr), os.cpu_count() or 1)
        with ThreadPoolExecutor(workers) as pool:
            resultados = list(pool.map(
                lambda idx: _ocr_pagina(pdf_arg, idx, pagina_inicial_absoluta + idx), paginas_ocr))

    resultados_pagina: dict[int, str] = {}
    diagnosticos_pagina: dict[int, dict] = {}
    for idx, texto, diagnostico in resultados:
        if texto.startswith("[ERRO"):
            log.error("Fase 4 | Peça %s | pág. %d | %s", num, idx + 1, texto)
        elif diagnostico["status"] == "pendente":
            log.error("Fase 4 | Peça %s | pág. %d | OCR pendente após autochecagem | %s",
                      num, idx + 1, diagnostico["qualidade"])
        else:
            log.debug("Fase 4 | Peça %s | pág. %d | %d palavras extraídas | %s | girada %s°",
                      num, idx + 1, len(texto.split()), diagnostico["estrategia"], diagnostico["angulo"])
        resultados_pagina[idx] = texto
        diagnosticos_pagina[idx] = diagnostico

    texto_final = "\n".join(resultados_pagina[idx] for idx in sorted(resultados_pagina))
    paginas = [diagnosticos_pagina[idx] for idx in sorted(diagnosticos_pagina)]
    pendentes = sum(1 for item in paginas if item["status"] == "pendente")
    diagnostico_peca = {
        "status": "pendente" if pendentes else "resolvido",
        "pendentes": pendentes,
        "paginas": paginas,
    }
    if retornar_diagnostico and retornar_paginas:
        return texto_final, diagnostico_peca, resultados_pagina
    return (texto_final, diagnostico_peca) if retornar_diagnostico else texto_final
