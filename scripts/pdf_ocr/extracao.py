"""PDF → texto por página: nativo quando presta, OCR quando não, pendência quando nem o OCR presta.

É a função que skills, agentes e o terminal chamam. Cada página sai com a
origem do texto:
    "nativo"   camada de texto do PDF;
    "ocr"      OCR aprovado pela avaliação de qualidade;
    "pendente" OCR reprovado: o texto é a melhor tentativa, mas precisa de
               conferência (ex.: leitura visual pelo agente).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path

import pymupdf

from pdf_ocr import cache, tesseract
from pdf_ocr.ocr import ESTRATEGIAS_PADRAO, Estrategia, ocr_paginas
from pdf_ocr.pagina import precisa_ocr, texto_nativo

ORIGENS = ("nativo", "ocr", "pendente")


@dataclass
class PaginaTexto:
    """Texto de uma página (numeração a partir de 1) e de onde veio."""

    pagina: int
    origem: str
    texto: str
    angulo: int | None = None
    metodo_angulo: str | None = None
    estrategia: dict | None = None
    qualidade: dict | None = field(default=None)

    def como_dict(self) -> dict:
        return asdict(self)


def extrair(caminho: str | Path, paginas: list[int] | None = None, forcar_ocr: bool = False,
            idioma: str = "por", estrategias: tuple[Estrategia, ...] = ESTRATEGIAS_PADRAO,
            usar_cache: bool = True, processos: int | None = None, raiz: Path | None = None) -> list[PaginaTexto]:
    """Extrai o texto das páginas pedidas (todas, se `paginas` for None).

    Parâmetros:
        paginas: números a partir de 1.
        forcar_ocr: OCR mesmo com texto nativo bom (ex.: fonte com mapeamento quebrado).
        estrategias: cascata de OCR (ver `ocr.ESTRATEGIAS_PADRAO`).
        usar_cache: reaproveita resultado anterior do mesmo PDF e parâmetros.
        processos: processos paralelos do OCR (None = nº de CPUs; 1 = sequencial).
        raiz: raiz do cofre (local do cache); None = localizar.

    Erros:
        FileNotFoundError, ValueError (página fora do PDF), TesseractIndisponivel.
    """
    caminho = Path(caminho)
    if not caminho.is_file():
        raise FileNotFoundError(f"PDF não encontrado: {caminho}")
    with pymupdf.open(caminho) as doc:
        total = len(doc)
        numeros = list(paginas) if paginas else list(range(1, total + 1))
        fora = [n for n in numeros if not 1 <= n <= total]
        if fora:
            raise ValueError(f"Página(s) fora do PDF ({total} páginas): {fora}")
        nativos = {n: texto_nativo(doc[n - 1]) for n in numeros}

    para_ocr = [n for n in numeros if forcar_ocr or precisa_ocr(nativos[n])]
    if not para_ocr:
        return [PaginaTexto(n, "nativo", nativos[n]) for n in numeros]

    parametros = {"paginas": numeros, "forcar_ocr": forcar_ocr, "idioma": idioma,
                  "estrategias": [asdict(e) for e in estrategias]}
    chave = cache.chave(caminho, parametros) if usar_cache else None
    if chave and (guardado := cache.ler(chave, raiz)) is not None:
        return [PaginaTexto(**p) for p in guardado]

    tesseract.exigir(idioma)
    resultados = ocr_paginas(caminho, [n - 1 for n in para_ocr], processos, idioma=idioma, estrategias=estrategias)
    saida = []
    for n in numeros:
        r = resultados.get(n - 1)
        if r is None:
            saida.append(PaginaTexto(n, "nativo", nativos[n]))
        else:
            saida.append(PaginaTexto(n, "ocr" if r.aprovado else "pendente", r.texto, r.angulo,
                                     r.metodo_angulo, asdict(r.estrategia), r.qualidade.como_dict()))
    if chave:
        cache.gravar(chave, [p.como_dict() for p in saida], raiz)
    return saida
