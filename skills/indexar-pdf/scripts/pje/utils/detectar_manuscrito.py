"""
Detecção de Manuscrito em Páginas

Módulo para classificar se uma página contém conteúdo predominantemente manuscrito,
misto ou impresso, usando análise de características visuais com OpenCV.

Estratégia:
  1. Edge detection (Canny) — manuscrito tem padrões mais orgânicos
  2. Análise de contornos — texto impresso é mais retangular
  3. Variação de espessura de traço — manuscrito varia mais

Score de manuscrito combina essas métricas.
"""

import sys
from io import BytesIO
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from pje.logger import get_logger

log = get_logger(__name__)


def _renderizar_pagina_cv2(page_fitz, dpi: int = 150) -> cv2.Mat:
    """Renderiza página PyMuPDF para numpy array (OpenCV format)."""
    try:
        import pymupdf as fitz  # import local: o módulo não depende de PyMuPDF fora daqui

        pix = page_fitz.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72))
        img_bytes = pix.tobytes("ppm")
        img_pil = Image.open(BytesIO(img_bytes))
        img_cv = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2GRAY)
        return img_cv
    except Exception as exc:
        log.warning(f"Erro ao renderizar página para detecção de manuscrito: {exc}")
        return None


def detectar_manuscrito(
    imagem_cv2: cv2.Mat,
    threshold_manuscrito: float = 0.6,
    threshold_misto: float = 0.55,
) -> dict:
    """
    Detecta se uma imagem contém conteúdo predominantemente manuscrito.

    Parâmetros
    ----------
    imagem_cv2 : cv2.Mat
        Imagem em escala de cinza (resultado de cv2.imread(..., cv2.IMREAD_GRAYSCALE))
    threshold_manuscrito : float
        Score acima deste valor = classificado como 'manuscrito'
    threshold_misto : float
        Score acima deste valor = classificado como 'misto' (entre misto e impresso)

    Retorna
    -------
    dict com chaves:
        - tipo: 'texto_impresso' | 'misto' | 'manuscrito'
        - score: float (0-1, pontuação de manuscrito)
        - motivos: list[str] com indicadores usados
        - detalhes: dict com métricas de suporte
    """

    if imagem_cv2 is None or imagem_cv2.size == 0:
        return {
            "tipo": "texto_impresso",
            "score": 0.0,
            "motivos": ["imagem_invalida"],
            "detalhes": {},
        }

    try:
        h, w = imagem_cv2.shape[:2]

        # === Métrica 1: Análise de bordas (edge density) ===
        # Manuscrito tem padrões de bordas mais ricos e variados
        edges = cv2.Canny(imagem_cv2, 50, 150)
        edge_density = np.count_nonzero(edges) / edges.size if edges.size > 0 else 0.0

        # === Métrica 2: Análise de contornos (rectangularity) ===
        # Texto impresso tem contornos mais regulares e retangulares
        contours, _ = cv2.findContours(edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        rectangularity_scores = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area > 10:  # Ignorar ruído
                x, y, w_cnt, h_cnt = cv2.boundingRect(cnt)
                rect_area = w_cnt * h_cnt
                if rect_area > 0:
                    rectangularity_scores.append(area / rect_area)

        avg_rectangularity = (
            np.mean(rectangularity_scores) if rectangularity_scores else 0.5
        )

        # === Métrica 3: Variação de espessura de traço ===
        # Manuscrito varia mais em espessura; texto impresso é uniforme
        laplacian = cv2.Laplacian(imagem_cv2, cv2.CV_64F)
        stroke_variance = np.std(laplacian)

        # === Métrica 4: Detecção de linhas retas (Hough) ===
        # Texto impresso tem mais linhas retas; manuscrito é mais curvo
        lsd = cv2.createLineSegmentDetector(0)
        lines = lsd.detect(edges)
        linha_count = len(lines[0]) if lines[0] is not None else 0
        # Normalizar pelo tamanho da imagem
        linha_densidade = linha_count / max(h, w) if max(h, w) > 0 else 0.0

        # === Score final (combinação ponderada) ===
        manuscrito_score = (
            (1 - avg_rectangularity) * 0.35  # Contornos menos retangulares
            + (stroke_variance / 100) * 0.35  # Variação maior de traço
            + (edge_density * 2) * 0.20  # Densidade de bordas moderada
            + (1 - min(linha_densidade / 0.05, 1.0)) * 0.10  # Menos linhas retas
        )

        # === Classificação ===
        detalhes = {
            "edge_density": round(edge_density, 4),
            "avg_rectangularity": round(avg_rectangularity, 4),
            "stroke_variance": round(stroke_variance, 2),
            "linha_densidade": round(linha_densidade, 4),
            "num_contours": len(contours),
            "num_linhas": linha_count,
        }

        if manuscrito_score > threshold_manuscrito:
            tipo = "manuscrito"
            motivos = ["contornos_irregulares", "variacao_traço", "bordas_organicas"]
        elif manuscrito_score > threshold_misto:
            tipo = "misto"
            motivos = ["padrões_mistos"]
        else:
            tipo = "texto_impresso"
            motivos = []

        return {
            "tipo": tipo,
            "score": round(manuscrito_score, 4),
            "motivos": motivos,
            "detalhes": detalhes,
        }

    except Exception as exc:
        log.error(f"Erro ao analisar manuscrito: {exc}")
        return {
            "tipo": "texto_impresso",
            "score": 0.0,
            "motivos": ["erro_analise"],
            "detalhes": {"erro": str(exc)},
        }


def detectar_manuscrito_em_pagina_fitz(
    page_fitz,
    dpi: int = 150,
    threshold_manuscrito: float = 0.6,
    threshold_misto: float = 0.55,
) -> dict:
    """
    Detecta manuscrito diretamente de uma página PyMuPDF.

    Renderiza a página e aplica detectar_manuscrito().
    """
    try:
        import pymupdf as fitz  # PyMuPDF

        # Renderizar página
        pix = page_fitz.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72))
        img_bytes = pix.tobytes("ppm")
        img_pil = Image.open(BytesIO(img_bytes))
        img_cv = cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2GRAY)

        resultado = detectar_manuscrito(
            img_cv,
            threshold_manuscrito=threshold_manuscrito,
            threshold_misto=threshold_misto,
        )
        return resultado

    except Exception as exc:
        log.error(f"Erro ao renderizar/analisar página: {exc}")
        return {
            "tipo": "texto_impresso",
            "score": 0.0,
            "motivos": ["erro_renderizacao"],
            "detalhes": {"erro": str(exc)},
        }
