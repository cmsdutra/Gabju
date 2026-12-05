"""Texto de PDF por página: nativo → OCR → pendência (módulo comum de OCR).

Substitui o OCR próprio do `cnis-calculator` e das fases 1, 3 e 4 do
`extrair-pje` (plano: 999_Sistema/Planos de Melhoria/Módulo Comum de OCR.md).

Módulos:
    tesseract   -> localizar o programa, conferir idiomas, ler imagem (texto + confiança), OSD
    qualidade   -> métricas e aprovação do texto de OCR (inclui confiança média)
    orientacao  -> endireitar a página (OSD; reserva: teste dos 4 ângulos)
    ocr         -> OCR de página com cascata de estratégias; várias páginas em paralelo
    pagina      -> texto nativo e "precisa de OCR?"
    cache       -> cache por conteúdo do PDF em diretório temporário
    extracao    -> `extrair()`, que junta tudo
    comandos    -> comando de terminal `pdf texto`

Requisitos: PyMuPDF e Pillow (venv do cofre) + programa `tesseract` com idiomas `por` e `osd`.
"""

# Carregamento sob demanda (PEP 562): importar `chaos.pdf` não carrega PyMuPDF
# nem Pillow; o CLI do cofre registra este grupo em toda execução.
from importlib import import_module

_EXPORTS = {
    "PaginaTexto": "extracao", "extrair": "extracao",
    "ESTRATEGIAS_PADRAO": "ocr", "Estrategia": "ocr", "ResultadoOCR": "ocr",
    "ocr_pagina": "ocr", "ocr_paginas": "ocr",
    "TesseractIndisponivel": "tesseract",
}
_SUBMODULOS = {"cache", "comandos", "extracao", "ocr", "orientacao", "pagina", "qualidade", "tesseract"}

__all__ = sorted(_EXPORTS)


def __getattr__(nome: str):
    if nome in _EXPORTS:
        return getattr(import_module(f"chaos.pdf.{_EXPORTS[nome]}"), nome)
    if nome in _SUBMODULOS:
        return import_module(f"chaos.pdf.{nome}")
    raise AttributeError(f"module 'chaos.pdf' has no attribute {nome!r}")
