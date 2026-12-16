"""Texto de PDF por página: nativo → OCR → pendência (módulo comum de OCR).

Usado pelo leitor de CNIS (`esp-previdenciario`) e pelo extrator do PJe (`indexar-pdf`).

Módulos:
    tesseract   -> localizar o programa, conferir idiomas, ler imagem (texto + confiança), OSD
    qualidade   -> métricas e aprovação do texto de OCR (inclui confiança média)
    orientacao  -> endireitar a página (OSD; reserva: teste dos 4 ângulos)
    ocr         -> OCR de página com cascata de estratégias; várias páginas em paralelo
    pagina      -> texto nativo e "precisa de OCR?"
    cache       -> cache por conteúdo do PDF em diretório temporário
    extracao    -> `extrair()`, que junta tudo

Requisitos: PyMuPDF e Pillow + programa `tesseract` com idiomas `por` e `osd`.
"""

# Carregamento sob demanda (PEP 562): importar `pdf_ocr` não carrega PyMuPDF nem Pillow.
from importlib import import_module

_EXPORTS = {
    "PaginaTexto": "extracao", "extrair": "extracao",
    "ESTRATEGIAS_PADRAO": "ocr", "Estrategia": "ocr", "ResultadoOCR": "ocr",
    "ocr_pagina": "ocr", "ocr_paginas": "ocr",
    "TesseractIndisponivel": "tesseract",
}
_SUBMODULOS = {"cache", "extracao", "ocr", "orientacao", "pagina", "qualidade", "tesseract"}

__all__ = sorted(_EXPORTS)


def __getattr__(nome: str):
    if nome in _EXPORTS:
        return getattr(import_module(f".{_EXPORTS[nome]}", __name__), nome)
    if nome in _SUBMODULOS:
        return import_module(f".{nome}", __name__)
    raise AttributeError(f"module 'pdf_ocr' has no attribute {nome!r}")
