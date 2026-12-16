"""Extrator PJe: triagem do texto nativo, confinamento de caminhos e pasta de saída."""

import io
import json
import logging
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "skills/indexar-pdf/scripts"), str(ROOT / "scripts")]

import pymupdf  # noqa: E402

from pje.phases.phase3_extract import (  # noqa: E402
    _remover_ruido_pje as remover_ruido_pje,
    extrair_peca,
    linhas_repetidas,
    restaurar_reserva_nativa,
)

CARIMBO = [
    "Certifico o registro sob o no 1.097.169/25-0 em 28/03/2025 da empresa EXEMPLO COMERCIO LTDA,",
    "NIRE no 35239984152, protocolado sob o no SPP2530399868. Autenticacao: validar no portal",
    "em 31/03/2025 por FULANO DE TAL - Secretario Geral. A junta garante a autenticidade do",
    "registro e da certidao de inteiro teor quando visualizado diretamente no portal da junta.",
    "Este documento foi gerado pelo usuario 093.***.***-56 em 07/12/2026 13:59:23",
]
CORPO = [f"Clausula {i}: os socios resolvem alterar o contrato social da sociedade empresaria" for i in range(1, 16)]


def _imagem_com_texto(linhas: list[str]) -> bytes:
    """PNG de uma 'folha escaneada' com o texto desenhado (sem camada de texto)."""
    tmp = pymupdf.open()
    pg = tmp.new_page(width=500, height=700)
    for i, linha in enumerate(linhas):
        pg.insert_text((30, 40 + 22 * i), linha, fontsize=11)
    png = pg.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).tobytes("png")
    tmp.close()
    return png


def _pagina_escaneada(doc, carimbo=True, camada_ocr=False, pagina=1):
    pg = doc.new_page()
    area = pymupdf.Rect(40, 40, 570, 640)  # ~70% da página
    pg.insert_image(area, stream=_imagem_com_texto(CORPO))
    if camada_ocr:  # PDF pesquisável: texto invisível em cima da imagem
        for i, linha in enumerate(CORPO):
            pg.insert_text((50, 60 + 30 * i), linha, fontsize=9, render_mode=3)
    if carimbo:
        for i, linha in enumerate(CARIMBO):
            pg.insert_text((40, 670 + 22 * i), linha.replace("07/12/2026", f"0{pagina}/12/2026"), fontsize=7)
    return pg


class TesteRepeticao(unittest.TestCase):

    def test_linhas_repetidas(self):
        paginas = [f"Cabeçalho do escritório Advocacia Exemplo\nTexto próprio da página {i} sobre o mérito\n"
                   f"Num. 123 - Pág. {i}" for i in range(1, 6)]
        repetidas = linhas_repetidas(paginas)
        self.assertIn("cabeçalho do escritório advocacia exemplo", repetidas)
        self.assertIn("texto próprio da página # sobre o mérito", repetidas)  # só difere no número
        self.assertEqual(linhas_repetidas(paginas[:1]), frozenset())     # uma página: nada a comparar
        self.assertNotIn("Cabeçalho", remover_ruido_pje(paginas[0], repetidas))
        # linha em só 2 de 5 páginas (< 60%) não é repetição
        self.assertEqual(linhas_repetidas(["Linha comum entre duas", "Linha comum entre duas", "a", "b", "c"]),
                         frozenset())


class TesteTriagem(unittest.TestCase):

    def test_carimbo_repetido_sobre_documento_escaneado_vai_para_ocr(self):
        doc = pymupdf.open()
        for i in range(1, 5):
            _pagina_escaneada(doc, pagina=i)
        r = extrair_peca("1", doc)
        self.assertEqual(r["paginas_ocr"], [0, 1, 2, 3])
        self.assertEqual(r["diagnostico_paginas"][0]["palavras_uteis"], 0)
        self.assertEqual(r["reserva_nativa"], {})  # o nativo era só carimbo: sem reserva

    def test_pagina_unica_com_imagem_nao_lida_vai_para_ocr_com_reserva(self):
        doc = pymupdf.open()
        _pagina_escaneada(doc)
        r = extrair_peca("1", doc)
        self.assertEqual(r["paginas_ocr"], [0])
        self.assertEqual(r["diagnostico_paginas"][0]["motivos"], ["imagem_sem_texto_nativo"])
        self.assertIn("Certifico o registro", r["reserva_nativa"][0])

    def test_pdf_pesquisavel_com_texto_sobre_a_imagem_e_aprovado(self):
        doc = pymupdf.open()
        _pagina_escaneada(doc, camada_ocr=True)
        r = extrair_peca("1", doc)
        self.assertEqual(r["paginas_ocr"], [])

    def test_texto_digitado_sem_imagem_grande_e_aprovado(self):
        doc = pymupdf.open()
        for _ in range(3):
            pg = doc.new_page()
            for i, linha in enumerate(CORPO + CARIMBO):
                pg.insert_text((40, 60 + 22 * i), linha, fontsize=10)
        self.assertEqual(extrair_peca("1", doc)["paginas_ocr"], [])

    def test_ocr_que_falha_devolve_o_texto_nativo(self):
        res3 = {"paginas_texto": [{"pagina": 1, "texto": "", "fonte": "ocr_pendente"},
                                  {"pagina": 2, "texto": "", "fonte": "ocr_pendente"}],
                "reserva_nativa": {0: "Legenda da figura 1 digitada."}}
        diag = {"status": "pendente", "pendentes": 2,
                "paginas": [{"pagina": 1, "status": "pendente"}, {"pagina": 2, "status": "pendente"}]}
        textos = {0: "[ERRO OCR: ...]", 1: "lixo"}
        self.assertEqual(restaurar_reserva_nativa(res3, diag, textos), [0])
        self.assertEqual(res3["paginas_texto"][0], {"pagina": 1, "texto": "Legenda da figura 1 digitada.",
                                                     "fonte": "nativo"})
        self.assertEqual((diag["pendentes"], diag["paginas"][0]["status"]), (1, "nativo_mantido"))
        self.assertNotIn(0, textos)
        # OCR bem-sucedido: fica o OCR (lê também o conteúdo da imagem)
        res3["paginas_texto"][0]["fonte"] = "ocr_pendente"
        diag2 = {"status": "resolvido", "pendentes": 0, "paginas": [{"pagina": 1, "status": "resolvido"}]}
        self.assertEqual(restaurar_reserva_nativa(res3, diag2, {0: "texto bom"}), [])


class TestePastaDeSaida(unittest.TestCase):
    """Duas extrações do mesmo processo no mesmo segundo não dividem a pasta (nem o log)."""

    def test_mesmo_segundo_nao_colide(self):
        from pje.main import _criar_output_dir

        processo = "0000001-01.2026.4.01.0000"
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "saida"
            pastas = [_criar_output_dir(base, processo, "20261207_100000") for _ in range(3)]
            self.assertEqual([p.name for p in pastas], [f"{processo}_20261207_100000",
                                                        f"{processo}_20261207_100000_2",
                                                        f"{processo}_20261207_100000_3"])


class TesteCaminhoConfinado(unittest.TestCase):
    """O caminho_txt do índice nunca sai da pasta da extração."""

    def test_verificar_aplicar_e_agente_nao_saem_da_pasta(self):
        from pje import verificar_textos
        from pje.phases.phase6_agent_api import obter_peca
        with tempfile.TemporaryDirectory() as d:
            base = Path(d) / "extracao"
            (base / "texts").mkdir(parents=True)
            (base / "texts" / "1.txt").write_text("ok", encoding="utf-8")
            segredo = Path(d) / "segredo.txt"
            segredo.write_text("não deveria sair", encoding="utf-8")
            self.assertEqual(verificar_textos.caminho_do_texto(base, "texts\\1.txt"), (base / "texts/1.txt").resolve())
            self.assertIsNone(verificar_textos.caminho_do_texto(base, "../segredo.txt"))
            self.assertIsNone(verificar_textos.caminho_do_texto(base, str(segredo)))  # absoluto descarta a base
            self.assertIsNone(verificar_textos.caminho_do_texto(base, None))

            indice = base / "index.json"
            indice.write_text(json.dumps({"pecas": [{"num": "1", "num_paginas": 1, "caminho_txt": "../segredo.txt"}]}),
                              encoding="utf-8")
            resposta = obter_peca("1", indice)
            self.assertTrue(resposta.startswith("[ERRO"))
            self.assertNotIn("segredo", resposta)  # a mensagem não revela o caminho
            self.assertEqual(verificar_textos.verificar_peca({"num": "1", "caminho_txt": "../segredo.txt"}, base)["erro"],
                             "txt_ausente")

            transcricao = Path(d) / "transcricao.txt"
            transcricao.write_text("texto novo", encoding="utf-8")
            with redirect_stderr(io.StringIO()):
                codigo = verificar_textos.main(["aplicar", "--indice", str(indice), "--num", "1", "--pagina", "1",
                                                "--transcricao", str(transcricao)])
            self.assertEqual(codigo, 2)
            self.assertEqual(segredo.read_text(encoding="utf-8"), "não deveria sair")

    def test_peca_sem_texto_e_txt_ausente(self):
        # A Fase 5 grava caminho_txt null quando a peça sai sem texto: antes, AttributeError.
        from pje import verificar_textos
        with tempfile.TemporaryDirectory() as d:
            r = verificar_textos.verificar_peca({"num": "7", "caminho_txt": None}, Path(d))
            self.assertEqual(r["erro"], "txt_ausente")
            self.assertIsNone(r["arquivo"])


if __name__ == "__main__":
    unittest.main()
