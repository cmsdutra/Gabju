"""O módulo comum de OCR é autocontido: todos os nomes exportados carregam sem pacote externo."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import pdf_ocr  # noqa: E402


class PdfOcrTest(unittest.TestCase):
    def test_exportacoes_carregam(self):
        for nome, modulo in pdf_ocr._EXPORTS.items():
            with self.subTest(nome=nome):
                self.assertIsNotNone(getattr(pdf_ocr, nome))
                self.assertIsNotNone(getattr(pdf_ocr, modulo))


if __name__ == "__main__":
    unittest.main()
