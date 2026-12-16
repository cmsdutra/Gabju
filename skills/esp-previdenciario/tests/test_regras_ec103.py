"""Regras da EC 103/2019 e leitura do CNIS, com dados fictícios.

Só usa competências cobertas pela tabela estática de salário mínimo (sem rede), salvo o teste
de paridade da planilha, que exige LibreOffice.
"""

import ast
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import gerar_planilha_cnis as cc  # noqa: E402
import leitura  # noqa: E402

CABECALHO = (
    "CNIS - Cadastro Nacional de Informações Sociais\n"
    "Extrato Previdenciário 23/10/2026 10:00:00\n"
    "Identificação do Filiado\n"
    "NIT: 000.00000.00-0 CPF: 000.000.000-00 Nome: FULANA DE TAL\n"
    "Data de nascimento: 01/07/1983 Nome da mãe: BELTRANA DE TAL\n"
    "Relações Previdenciárias\n"
)


def _remun(ini_mes, ini_ano, fim_mes, fim_ano, valor=3000.0, indicadores=""):
    out, m, a = [], ini_mes, ini_ano
    while (a, m) <= (fim_ano, fim_mes):
        out.append({"competencia": f"{m:02d}/{a}", "remuneracao": valor, "indicadores": indicadores})
        m, a = (1, a + 1) if m == 12 else (m + 1, a)
    return out


def _vinculo(seq, ini, fim, remun, origem="CNIS", cod="01", empregador=None, **extra):
    v = {"seq": seq, "origem": origem, "cod_recolhimento": cod, "nit": "", "cnpj": "",
         "empregador": empregador or f"EMP {seq}", "data_inicio": ini, "data_fim": fim, "ult_remun": "",
         "remunerações": remun}
    v.update(extra)
    return v


def _regras(*args, **kwargs):
    return {r["id"]: r for r in cc.analisar_transicoes_ec103(*args, **kwargs)}


class TestExtracao(unittest.TestCase):
    def test_1_milhar_truncado_vira_aviso(self):
        texto = CABECALHO + (
            "8 000.00000.00-0 00.000.000/0001-00 ALFA-BETA COMERCIO LTDA Empregado ou Agente "
            "16/08/2012 29/01/2019 01/2019 IEAN\n"
            "Remunerações\n"
            "08/2012 570,80 09/2012 1.070,25 10/2012 491,51\n"
            "11/2012 1.100,00 12/2012 1.212,00\n"
        )
        r = leitura.parse_cnis_text([texto])
        rems = {x["competencia"]: x for x in r["vinculos"][0]["remunerações"]}
        self.assertIn("conferir", rems["10/2012"])          # 491,51 < S.M. de 2012 (622,00)
        self.assertNotIn("conferir", rems["08/2012"])       # 1º mês do vínculo: incompleto é normal
        self.assertNotIn("conferir", rems["09/2012"])
        self.assertTrue(any("Seq 8" in a and "milhar" in a for a in r["avisos_extracao"]))

    def test_1_lancamento_complementar_nao_e_truncamento(self):
        # IREM-ACD: diferença de acordo, pequena por natureza, junto do salário do mês.
        texto = CABECALHO + (
            "8 000.00000.00-0 00.000.000/0003-00 GAMA LTDA Empregado ou Agente 01/01/2015 31/12/2017 12/2017\n"
            "Remunerações\n"
            "01/2016 2.643,35 01/2016 299,44 IREM-ACD 02/2016 2.925,68\n"
        )
        r = leitura.parse_cnis_text([texto])
        self.assertFalse(any("milhar" in a for a in r.get("avisos_extracao", [])))

    def test_2_coluna_perdida_vira_aviso(self):
        # Tabela de recolhimentos em duas colunas: o OCR leu só a da esquerda (meses alternados).
        linhas = []
        for ano in (2020, 2021):
            for mes in range(1, 13, 2):
                linhas.append(f"{mes:02d}/{ano} 20/{mes:02d}/{ano} 55,00 1.100,00 IREC-MEI")
        texto = CABECALHO + (
            "9 000.00000.00-0 RECOLHIMENTO Contribuinte Individual 01/01/2020 31/12/2021\n"
            "Contribuições\n" + "\n".join(linhas) + "\n"
        )
        r = leitura.parse_cnis_text([texto])
        self.assertEqual(len(r["vinculos"][0]["remunerações"]), 12)
        aviso = [a for a in r["avisos_extracao"] if a.startswith("Seq 9")]
        self.assertTrue(aviso and "12 competência(s)" in aviso[0], aviso)

    def test_3_indicadores_e_tipo_de_filiado(self):
        texto = CABECALHO + (
            "6 000.00000.00-0 00.000.000/0002-00 SICRANA DE TAL Empregado Doméstico 02/06/2008 07/2008\n"
            "Remunerações\n06/2008 401,17 07/2008 415,00\n"
            "8 000.00000.00-0 00.000.000/0001-00 ALFA-BETA COMERCIO LTDA Empregado ou Agente "
            "16/08/2012 29/01/2019 01/2019 IEAN\n"
            "9 000.00000.00-0 RECOLHIMENTO Contribuinte Individual 01/09/2019 31/08/2026 IREC-INDPEND\n"
        )
        vs = {v["seq"]: v for v in leitura.parse_cnis_text([texto])["vinculos"]}
        self.assertEqual(vs[6]["tipo_filiado"], "Empregado Doméstico")
        self.assertEqual(vs[8]["indicadores_vinculo"], "IEAN")          # ALFA-BETA não é indicador
        self.assertEqual(vs[8]["tipo_filiado"], "Empregado ou Agente Público")
        self.assertEqual(vs[9]["indicadores_vinculo"], "IREC-INDPEND")
        self.assertEqual(vs[9]["tipo_filiado"], "Contribuinte Individual")

    def test_3_indicadores_no_formato_rotulado(self):
        texto = ("Seq. 8\nNIT 000.00000.00-0\nCódigo Emp. 00.000.000/0001-00\n"
                 "Tipo Filiado no Vínculo Empregado Doméstico\nData Início 16/08/2012\nIndicadores IEAN\n"
                 "Competência 09/2012\nRemuneração 1.070,25\n")
        v = leitura.parse_cnis_labeled_text(texto)["vinculos"][0]
        self.assertEqual(v["indicadores_vinculo"], "IEAN")
        self.assertEqual(v["tipo_filiado"], "Empregado Doméstico")
        self.assertEqual(v["remunerações"][0]["indicadores"], "")

    def test_salario_maternidade_identificado(self):
        texto = CABECALHO + "10 000.00000.00-0 0000000000 Benefício 80 - SALARIO MATERNIDADE 15/04/2020 12/08/2020\n"
        v = leitura.parse_cnis_text([texto])["vinculos"][0]
        self.assertEqual(v["especie_beneficio"], "80")
        self.assertEqual(v["empregador"], "Benefício B80 - Salário-Maternidade")
        self.assertEqual((v["data_inicio"], v["data_fim"]), ("15/04/2020", "12/08/2020"))


class TestCoeficiente(unittest.TestCase):
    def test_4_pontos_paga_60_mais_2_e_nao_100(self):
        # Homem, 36 anos completos de contribuição: 60% + 2% x (36 - 20) = 92%.
        r = _regras("M", date(1955, 1, 1), date(2026, 1, 1), 365 * 36 + 10, 365 * 30, media_pbc=1000.0)
        self.assertEqual(r["pontos"]["situacao"], "Elegível")
        self.assertAlmostEqual(r["pontos"]["rmi_estimada"], 920.0)
        self.assertAlmostEqual(r["pedagio100"]["rmi_estimada"], 1000.0)  # só o pedágio de 100% paga integral

    def test_5_mulher_acrescimo_acima_de_15_anos(self):
        # Mulher, 31 anos: 60% + 2% x (31 - 15) = 92% em pontos, idade progressiva e idade.
        r = _regras("F", date(1962, 1, 1), date(2026, 1, 1), 365 * 31 + 10, 365 * 25, media_pbc=1000.0)
        for regra in ("pontos", "idade_progressiva", "idade"):
            self.assertAlmostEqual(r[regra]["rmi_estimada"], 920.0, msg=regra)

    def test_5_coeficiente_geral_da_planilha_segue_o_sexo(self):
        import inspect
        fonte = inspect.getsource(cc.gerar_planilha_excel)
        self.assertIn("TRUNC(B11/365)-{15 if sexo == 'F' else 20}", fonte)


class TestProjecao(unittest.TestCase):
    def test_6_pontos_atravessa_2033(self):
        # Mulher nascida em 01/07/1983, 8,78 anos na DER de 25/11/2026: com a tabela de 2026
        # (93 pontos) a data sairia em 2048; com a subida até 100 pontos em 2033, só em 2050.
        r = _regras("F", date(1983, 7, 1), date(2026, 11, 25), 3206, 0)
        d = r["pontos"]["data_cumprimento"]
        self.assertEqual((d.year, d.month), (2050, 12))
        idade = (d - date(1983, 7, 1)).days / 365.25
        tempo = (3206 + ((d.year - 2026) * 12 + d.month - 11) * 30) / 365
        self.assertGreaterEqual(idade + tempo, 100)

    def test_6_idade_progressiva_atravessa_2031(self):
        # Mulher com 30 anos de contribuição e 57 anos em 2026: a idade exigida em 2026 é 59,5,
        # mas sobe 6 meses por ano. Nascida em 01/01/1969: 59,5 em 07/2028, quando já se exigem
        # 60,5; 60,5 em 07/2029 (exigidos 61); 61,5 em 01/07/2030, exatamente o exigido em 2030.
        # Com a tabela do ano da DER, a data sairia em 01/07/2028.
        r = _regras("F", date(1969, 1, 1), date(2026, 1, 15), 365 * 30 + 100, 365 * 25)
        self.assertEqual(r["idade_progressiva"]["data_cumprimento"], date(2030, 7, 1))

    def test_6_idade_progressiva_teto_de_62_em_2031(self):
        # Nascida em 01/01/1972: 59 em 2031, quando a exigência já parou em 62 → 01/01/2034.
        r = _regras("F", date(1972, 1, 1), date(2026, 1, 15), 365 * 30 + 100, 365 * 25)
        self.assertEqual(r["idade_progressiva"]["data_cumprimento"], date(2034, 1, 1))

    def test_6_elegivel_na_der_nao_projeta(self):
        r = _regras("M", date(1960, 1, 1), date(2026, 1, 1), 365 * 40, 365 * 34)
        self.assertEqual(r["pontos"]["data_cumprimento"], date(2026, 1, 1))
        self.assertTrue(r["pontos"]["ja_cumprido"])


class TestTempo(unittest.TestCase):
    def _mei_e_maternidade(self):
        rem = _remun(9, 2019, 8, 2020, valor=1045.0, indicadores="IREC-MEI, IREC-LC123")
        for x in rem:
            if x["competencia"].endswith("/2019"):
                x["remuneracao"] = 998.0
            if x["competencia"] in ("05/2020", "06/2020"):
                x["remuneracao"] = 6.0  # abaixo do mínimo, dentro do salário-maternidade
        mei = _vinculo(9, "01/09/2019", "31/08/2020", rem, origem="RECOLHIMENTO", cod="06")
        b80 = _vinculo(10, "15/04/2020", "12/08/2020", [], origem="Benefício", cod="12",
                       empregador="Benefício Previdenciário", especie_beneficio="80")
        return mei, b80

    def test_7_salario_maternidade_conta_sem_remuneracao(self):
        _, b80 = self._mei_e_maternidade()
        calc, total, _, _ = cc.calcular_vinculos([b80])
        self.assertEqual(total, 150)  # 04 a 08/2020, mês cheio

    def test_7_maternidade_cobre_competencias_abaixo_do_minimo_do_mei(self):
        mei, b80 = self._mei_e_maternidade()
        calc, total, _, _ = cc.calcular_vinculos([mei, b80])
        # MEI: 12 competências, 05 e 06/2020 descartadas (R$ 6,00) = 300 dias; B80 entra com 05 e 06.
        self.assertEqual(calc[0]["dias_liquidos"], 300)
        self.assertEqual(calc[1]["dias_liquidos"], 60)
        self.assertEqual(total, 360)

    def test_8_plano_simplificado_fora_das_regras_de_tempo(self):
        mei, b80 = self._mei_e_maternidade()
        calc, total, pre, _ = cc.calcular_vinculos([mei, b80])
        simp, simp_pre = cc.apurar_plano_simplificado(calc)
        # 300 dias de MEI menos 04, 07 e 08/2020, que o salário-maternidade cobre por inteiro.
        # Antes da Reforma: 09 a 11/2019 (90 dias); depois: 12/2019 a 03/2020 (120 dias). 04, 07 e
        # 08/2020 são cobertos por inteiro pelo salário-maternidade, que conta para tudo.
        self.assertEqual(simp, 210)
        self.assertEqual(simp_pre, 90)

    def test_8_complementada_conta_para_tempo(self):
        rem = _remun(1, 2021, 12, 2021, valor=1100.0, indicadores="IREC-LC123")
        rem[0]["complementada"] = True
        calc, *_ = cc.calcular_vinculos([_vinculo(1, "01/01/2021", "31/12/2021", rem, origem="RECOLHIMENTO", cod="06")])
        self.assertEqual(cc.apurar_plano_simplificado(calc)[0], 330)

    def test_8_regras_descontam_e_idade_nao(self):
        r = _regras("F", date(1983, 7, 1), date(2026, 11, 25), 5576, 3000, dias_plano_simplificado=2370,
                    media_pbc=1000.0)
        self.assertIn("Tempo apurado: 8.78a", r["pontos"]["detalhe"])
        self.assertIn("Tempo apurado: 15.28a", r["idade"]["detalhe"])
        self.assertEqual(r["idade"]["data_cumprimento"], date(2045, 7, 1))


class TestRegraDeIdade(unittest.TestCase):
    def test_9_filiado_antes_da_reforma_usa_art_18(self):
        # Homem filiado antes de 13/11/2019 com 16 anos: art. 18 exige 15 (o art. 19 exigiria 20).
        r = _regras("M", date(1958, 1, 1), date(2026, 1, 1), 365 * 16, 365 * 10, filiado_antes_reforma=True)
        self.assertIn("art. 18", r["idade"]["regra"])
        self.assertEqual(r["idade"]["situacao"], "Elegível")

    def test_9_filiado_depois_usa_art_19(self):
        r = _regras("M", date(1958, 1, 1), date(2026, 1, 1), 365 * 16, 0, filiado_antes_reforma=False)
        self.assertIn("art. 19", r["idade"]["regra"])
        self.assertEqual(r["idade"]["situacao"], "Não elegível")

    def test_9_filiacao_pelos_vinculos(self):
        antes, *_ = cc.calcular_vinculos([_vinculo(1, "01/01/2015", "31/12/2020", _remun(1, 2015, 12, 2020))])
        depois, *_ = cc.calcular_vinculos([_vinculo(1, "01/02/2020", "31/12/2020", _remun(2, 2020, 12, 2020))])
        self.assertTrue(cc.filiado_antes_da_reforma(antes))
        self.assertFalse(cc.filiado_antes_da_reforma(depois))


class TestPedagio50(unittest.TestCase):
    def test_fator_previdenciario_e_obrigatorio(self):
        # Decreto 3.048/99, art. 188-K, §§ 2º e 3º: média x fator, sem opção pela média integral.
        r = _regras("M", date(1966, 1, 1), date(2026, 1, 1), 365 * 37, 365 * 34, 25.0, media_pbc=1000.0)["pedagio50"]
        fator = cc.calcular_fator_previdenciario(37.0, (date(2026, 1, 1) - date(1966, 1, 1)).days / 365.25, 25.0)
        self.assertLess(fator, 1)
        self.assertEqual(r["situacao"], "Elegível")
        self.assertAlmostEqual(r["rmi_estimada"], 1000.0 * fator)

    def test_exige_mais_de_33_ou_28_anos_na_reforma(self):
        for sexo, anos in (("M", 33), ("F", 28)):
            no_limite = _regras(sexo, date(1966, 1, 1), date(2026, 1, 1), 365 * 37, 365 * anos)["pedagio50"]
            acima = _regras(sexo, date(1966, 1, 1), date(2026, 1, 1), 365 * 37, 365 * anos + 1)["pedagio50"]
            self.assertTrue(no_limite["situacao"].startswith("Não aplicável"))
            self.assertFalse(acima["situacao"].startswith("Não aplicável"))


class TestLinhaDeComando(unittest.TestCase):
    """Os scripts documentados na skill executam de fato quando chamados pelo terminal."""

    def _rodar(self, nome, *args):
        return subprocess.run([sys.executable, str(SCRIPTS / nome), *map(str, args)], capture_output=True,
                              text=True, encoding="utf-8", env={**os.environ, "PYTHONUTF8": "1"})

    def test_extrair_grava_json(self):
        with tempfile.TemporaryDirectory() as tmp:
            entrada, saida = Path(tmp, "cnis.txt"), Path(tmp, "cnis.json")
            entrada.write_text("Seq. 1\nNIT 000.00000.00-0\nData Início 16/08/2012\nCompetência 09/2012\n"
                               "Remuneração 1.070,25\n", encoding="utf-8")
            r = self._rodar("extrair_cnis.py", entrada, "--out", saida)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(saida.is_file())

    def test_planilha_e_pdf_respondem(self):
        for nome in ("gerar_planilha_cnis.py", "pdf_judicial.py"):
            r = self._rodar(nome, "--help")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("usage", r.stdout)


class TestMotoresIguais(unittest.TestCase):
    """As funções comuns a `_cnis_engine.py` e `gerar_planilha_cnis.py` têm de ser idênticas."""

    def test_funcoes_comuns_identicas(self):
        def funcoes(nome):
            arvore = ast.parse((SCRIPTS / nome).read_text(encoding="utf-8"))
            return {n.name: ast.dump(n) for n in arvore.body if isinstance(n, ast.FunctionDef)}

        motor, planilha = funcoes("_cnis_engine.py"), funcoes("gerar_planilha_cnis.py")
        comuns = (motor.keys() & planilha.keys()) - {"gerar_planilha_excel"}
        self.assertIn("analisar_transicoes_ec103", comuns)
        self.assertEqual([n for n in sorted(comuns) if motor[n] != planilha[n]], [])


@unittest.skipUnless(shutil.which("soffice") or shutil.which("libreoffice"), "LibreOffice ausente")
class TestParidadePlanilha(unittest.TestCase):
    """A aba Tempo de Contribuição calcula sozinha: as fórmulas têm de dar os mesmos dias que o Python."""

    def test_dias_liquidos_iguais_aos_do_python(self):
        import openpyxl
        import mps_indices as mps

        ci = _remun(1, 2019, 6, 2021, 1100.0, "IREC-LC123")
        for x in ci:
            if x["competencia"] in ("03/2020", "04/2020", "09/2020"):
                x["remuneracao"] = 50.0  # descartadas: não geram tempo nem cobrem o mês
        vinculos = [
            _vinculo(1, "10/03/2015", "20/12/2019", _remun(3, 2015, 12, 2019, 2500.0),
                     especialidade=[{"inicio": "10/03/2015", "fim": "20/12/2019", "fator": 1.2}]),
            _vinculo(2, "01/01/2019", "30/06/2021", ci, origem="RECOLHIMENTO", cod="06"),
            _vinculo(3, "10/03/2020", "07/07/2020", [], origem="Benefício", cod="12", especie_beneficio="80"),
            _vinculo(4, "15/09/2020", "31/12/2021", _remun(9, 2020, 12, 2021, 1800.0)),
        ]
        calc, *_ = cc.calcular_vinculos(vinculos, "31/12/2021")
        esperado = [s["dias_liquidos"] for v in calc for s in v["segmentos"]]
        with tempfile.TemporaryDirectory() as tmp:
            tabela = mps.get_mps_indices("08/2026", cache_dir=tmp)
            xlsx = os.path.join(tmp, "p.xlsx")
            cc.gerar_planilha_excel({"nome": "X", "cpf": "", "nit": "", "data_nascimento": "01/01/1980"}, calc,
                                    cc.calcular_valores(vinculos, tabela), tabela, xlsx, der_str="31/12/2021")
            saida = os.path.join(tmp, "recalculada")
            perfil = Path(tmp, "perfil-lo").as_uri()  # perfil próprio: não colide com LibreOffice aberto
            subprocess.run([shutil.which("soffice") or shutil.which("libreoffice"), f"-env:UserInstallation={perfil}",
                            "--headless", "--convert-to", "xlsx", "--outdir", saida, xlsx],
                           check=True, capture_output=True, timeout=300)
            ws = openpyxl.load_workbook(os.path.join(saida, "p.xlsx"), data_only=True)["Tempo de Contribuição"]
            obtido = [ws.cell(r, 12).value for r in range(5, 5 + len(esperado))]
        self.assertEqual(obtido, esperado)


if __name__ == "__main__":
    unittest.main()
