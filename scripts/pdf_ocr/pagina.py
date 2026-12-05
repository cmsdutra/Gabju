"""Texto nativo da página e a decisão "precisa de OCR?".

Regra (a mesma do `extrair-pje`): texto nativo bom nunca é trocado por OCR.
A decisão olha só o texto nativo, e não a cobertura de imagem: o CNIS real da
base tem o texto desenhado em curvas vetoriais (0 caractere nativo e 1–2% de
imagem), e só o volume de texto aproveitável revela que precisa de OCR.

Triagens mais finas (ruído de cabeçalho do PJe, manuscrito) ficam em quem
chama, que pode usar `ocr.ocr_pagina` direto.
"""

from __future__ import annotations

import re

import pymupdf

MIN_ALFANUM_NATIVO = 50
MIN_RATIO_NATIVO = 0.6

_ALFANUM = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]")


def texto_nativo(pagina: pymupdf.Page) -> str:
    """Camada de texto do PDF (vazia em página escaneada ou com texto vetorizado)."""
    return pagina.get_text("text")


def precisa_ocr(texto: str) -> bool:
    """True se o texto nativo é pouco ou ilegível (ex.: fonte com codificação quebrada)."""
    total = len(texto.strip())
    alfanum = len(_ALFANUM.findall(texto))
    return alfanum < MIN_ALFANUM_NATIVO or (alfanum / total if total else 0.0) < MIN_RATIO_NATIVO
