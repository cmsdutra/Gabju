"""Varredura de PDF: o que o leitor humano não vê, mas o agente lê.

Aponta texto invisível (modo de renderização 3, opacidade zero, fonte branca,
corpo menor que 3 pt, fora da página), ações automáticas e JavaScript no
catálogo, arquivos embutidos e anotações; depois varre o texto de cada página
com `texto.varrer_texto`.

Depende do PyMuPDF (venv do cofre). Sem ele, devolve um achado
`dependencia-ausente` em vez de falhar, para não interromper a varredura dos
demais arquivos.
"""

from __future__ import annotations

import unicodedata

from injecao.achado import Achado, novo_achado
from injecao.padroes import CARIMBOS_PJE
from injecao.texto import varrer_texto


def _so_formatacao(texto: str) -> bool:
    """True se o trecho só tem espaços ou formatação (Unicode Cf/Zs), sem
    conteúdo legível e sem Unicode Tags (U+E0000..U+E007F)."""
    for ch in texto:
        if ch.isspace():
            continue
        if unicodedata.category(ch) in {"Cf", "Zs"} and not (0xE0000 <= ord(ch) <= 0xE007F):
            continue
        return False
    return True


def _carimbo_pje(texto: str) -> bool:
    """True se o trecho corresponde estritamente a um carimbo canônico do PJe."""
    return any(p.match(texto) for p in CARIMBOS_PJE)


def _areas_de_imagem(pagina, fitz) -> list:
    """Retângulos das imagens da página, no sistema do texttrace (sem rotação) e no da
    página (o PyMuPDF não documenta em qual vem cada um; aceitar os dois é seguro: só
    decide se o texto invisível está sob imagem)."""
    try:
        caixas = [fitz.Rect(info["bbox"]) for info in pagina.get_image_info()]
    except Exception:
        return []
    return caixas + [c * pagina.derotation_matrix for c in caixas]


def varrer_pdf(arquivo: str, limite: int) -> list[Achado]:
    """Achados de um PDF: catálogo, texto oculto, anotações e o texto de cada página."""
    try:
        import pymupdf as fitz  # PyMuPDF (nome novo do pacote)
    except ImportError:
        return [Achado(arquivo, "-", "dependencia-ausente", "BAIXA",
                       "PyMuPDF indisponível: PDF não varrido (pip install pymupdf)", "")]

    achados: list[Achado] = []
    doc = fitz.open(arquivo)

    for chave in ("OpenAction", "AA", "JS", "JavaScript", "Launch", "EmbeddedFiles"):
        try:
            if doc.xref_get_key(-1, f"Root/{chave}")[0] != "null":
                achados.append(novo_achado(arquivo, "catálogo", "pdf-javascript",
                                     f"entrada /{chave} no catálogo do PDF", chave, limite))
        except Exception:
            pass
    try:
        if doc.embfile_count():
            achados.append(novo_achado(arquivo, "catálogo", "pdf-anexo",
                                 f"{doc.embfile_count()} arquivo(s) embutido(s)", "", limite))
    except Exception:
        pass

    for i, pagina in enumerate(doc, 1):
        local = f"pág. {i}"
        # O texttrace dá posições na página SEM rotação; `pagina.rect` é a página já
        # girada. Comparar os dois marcava como "fora da área visível" o texto de toda
        # página girada (falso positivo em massa no PJe, 2026-11-21).
        caixa = pagina.rect * pagina.derotation_matrix
        imagens = _areas_de_imagem(pagina, fitz)
        camada_ocr = 0

        try:
            trechos = pagina.get_texttrace()
        except Exception:
            trechos = []
        for t in trechos:
            texto = "".join(chr(c[0]) if isinstance(c, tuple) else "" for c in t.get("chars", []))
            texto = texto.strip()
            if not texto:
                continue
            motivo = None
            if t.get("type") == 3:
                bbox = t.get("bbox")
                if bbox and any(fitz.Rect(bbox).intersects(r) for r in imagens):
                    camada_ocr += 1  # OCR de escaneado: conteúdo segue para varrer_texto abaixo
                    continue
                motivo = "modo de renderização 3 (texto invisível)"
            elif t.get("opacity", 1) == 0:
                motivo = "opacidade zero"
            elif t.get("color") in (0xFFFFFF, 16777215) and t.get("type") == 0:
                motivo = "texto branco"
            elif 0 < t.get("size", 12) < 3:
                motivo = f"corpo {t.get('size'):.1f} (ilegível)"
            else:
                bbox = t.get("bbox")
                if bbox and not fitz.Rect(bbox).intersects(caixa):
                    if not _so_formatacao(texto) and not _carimbo_pje(texto):
                        motivo = "posicionado fora da área visível da página"
            if motivo:
                achados.append(novo_achado(arquivo, local, "texto-oculto-pdf", motivo, texto, limite))
        if camada_ocr:
            achados.append(novo_achado(arquivo, local, "camada-ocr",
                                       f"{camada_ocr} trecho(s) invisível(is) sob imagem (camada de OCR)", "", limite))

        for anot in pagina.annots() or []:
            conteudo = (anot.info.get("content") or "").strip()
            if conteudo:
                achados.append(novo_achado(arquivo, local, "pdf-anotacao",
                                     f"anotação {anot.type[1]}", conteudo, limite))

        achados.extend(varrer_texto(f"{arquivo} ({local})", pagina.get_text(), limite))

    doc.close()
    return achados
