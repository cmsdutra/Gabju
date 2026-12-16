"""Módulo 2 (Cálculo) do motor de CNIS — `CLI cnis calcular`.
Recebe o JSON canônico produzido pelo módulo 1 (`CLI cnis extrair`) e gera a planilha previdenciária
completa (.xlsx), estruturada em 4 abas:
  1. Quadro-Resumo (Dashboard executivo consolidado sem verbosidade)
  2. Tempo de Contribuição (Classificação por códigos, fórmulas matriciais dinâmicas e expansão manual)
  3. RMI (Consolidação de concomitâncias, teto do RGPS, atualização MPS)
  4. Parâmetros (Banco de dados de tipos de recolhimento codificados e histórico)
Não faz ingestão de .pdf/.txt nem OCR — é determinístico, "quase integralmente por script".
"""

import os
import sys
import json
import math
import re
import argparse
from datetime import datetime, date, timedelta
from calendar import monthrange
from typing import Dict, List, Any, Optional, Tuple

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from salario_minimo import get_salario_minimo, get_teto_rgps, format_currency_br, avisos_competencia, avisos_parametros
from mps_indices import MpsIndisponivel, get_mps_indices

DATA_REFORMA = date(2019, 11, 13)
CODES_MES_CHEIO_PRE = {"05", "06", "07", "08", "09", "10"}

TABELA_PARAMETROS_CODIGOS = [
    (1, "Empregado Urbano / Rural (CLT)", "Empregado", "Empregador (Empresa)", "Progressiva (7,5-14%)", "Sim (Absoluta)", "Sim", "Sim", "Vínculo comprovado gera tempo integral; salário ausente adota 1 S.M. (Art. 35, II)"),
    (2, "Empregado Doméstico (Pós-06/2015)", "Doméstico", "Empregador via eSocial", "DAE unificado", "Sim", "Sim", "Sim", "Equiparado a CLT; salário ausente adota 1 S.M."),
    (3, "Empregado Doméstico (Pré-06/2015)", "Doméstico", "Empregador Doméstico", "8% a 11% (GPS)", "Mitigada", "Sim", "Sim", "Exige CTPS idônea; na dúvida INSS exige guias quitadas"),
    (4, "Trabalhador Avulso", "Avulso", "Tomador / OGMO / Sindicato", "Folha de pagamento", "Sim", "Sim", "Sim", "Suprida por declaração oficial do OGMO/Sindicato"),
    (5, "Contribuinte Individual - Tomador PJ", "C.I.", "Empresa Tomadora (Lei 10.666)", "11% retido", "Sim", "Sim", "Sim", "Comprovada prestação de serviços (RPA/NF), gera tempo mesmo sem repasse"),
    (6, "Contribuinte Individual - Conta Própria", "C.I. / Autônomo", "Próprio Segurado", "20% (código 1007)", "Não", "Condicionada", "Sim", "0 dias líquidos. Ausência só é suprida com indenização (Art. 45-A)"),
    (7, "Contribuinte Individual - Simplificado", "C.I.", "Próprio Segurado", "11% sobre SM (cód 1163)", "Não", "Condicionada", "Não (Apenas Idade)", "0 dias p/ Tempo de Contribuição. Exige complementação de 9% + juros"),
    (8, "Microempreendedor Individual (MEI)", "C.I. Especial", "Próprio Segurado", "5% sobre SM (DAS-MEI)", "Não", "Condicionada", "Não (Apenas Idade)", "Se DAS não pago: 0 dias. Para tempo, exige complementação de 15%"),
    (9, "Segurado Facultativo - Normal", "Facultativo", "Próprio Segurado", "20% (código 1406)", "Não", "Condicionada", "Sim", "Proibido recolhimento retroativo sem inscrição prévia e tempestividade"),
    (10, "Facultativo - Baixa Renda", "Facultativo", "Próprio Segurado", "5% sobre SM (cód 1929)", "Não", "Condicionada", "Não (Apenas Idade)", "Se CadÚnico desatualizado, tempo é glosado até complementar para 11%/20%"),
    (11, "Segurado Especial (Produtor Rural)", "Segurado Especial", "Sub-rogação comercialização", "% sobre produção", "Sim (p/ tempo)", "Sim", "Sim (até 12/11/19)", "Tempo rural pré-2019 não tem salário no CNIS; gera tempo, RMI = 1 S.M."),
    (12, "Benefício Incapacidade Comum (B31)", "Beneficiário", "INSS", "Isento (SB entra no PBC)", "N/A", "Se intercalado", "Se intercalado", "Exige retorno imediato a atividade/recolhimento. Se não intercalar: 0 dias"),
    (13, "Benefício Acidentário (B91)", "Beneficiário", "INSS", "Isento", "N/A", "Sim", "Sim", "Suprido por processo de benefício acidentário/CAT"),
    (14, "Serviço Militar Obrigatório", "Militar", "Forças Armadas", "Não contributivo", "N/A", "Não", "Sim", "Suprido por Certificado de Reservista. Salário no PBC = 0"),
    (15, "Serviço Público / RPPS (via CTC)", "Servidor Efetivo", "Ente Federativo", "Regime Próprio", "N/A", "Conforme CTC", "Sim (recíproca)", "Requer certidão CTC original homologada com discriminação desde 07/1994"),
    (16, "Ajuste / Complementação EC 103", "Ajuste de Piso", "Próprio Segurado", "Diferença p/ SM (DARF 1872)", "Não", "Sim", "Sim", "Sem o recolhimento DARF: competência é descartada de tempo e RMI")
]

def parse_date_br(d_str: str) -> Optional[date]:
    """Converte 'DD/MM/AAAA' para objeto date."""
    if not d_str:
        return None
    try:
        parts = d_str.strip().split('/')
        return date(int(parts[2]), int(parts[1]), int(parts[0]))
    except Exception:
        return None

def format_date_br(d: Optional[date]) -> str:
    """Converte date para 'DD/MM/AAAA'."""
    if not d:
        return ""
    return d.strftime("%d/%m/%Y")

def dias_para_amd(dias_liquidos: int) -> str:
    """
    Critério padrão previdenciário do INSS:
    Ano = 365 dias, Mês = 30 dias.
    """
    if dias_liquidos <= 0:
        return "0A 0M 0D"
    anos = dias_liquidos // 365
    resto_ano = dias_liquidos % 365
    meses = resto_ano // 30
    dias = resto_ano % 30
    return f"{anos}A {meses}M {dias}D"

def _construir_segmentos_vinculo(dt_ini: date, dt_fim: date, especialidade_periodos: List[Dict[str, Any]]) -> List[Tuple[date, date, float, Optional[int]]]:
    """
    Quebra [dt_ini, dt_fim] em segmentos cronológicos contíguos nos pontos de corte da
    Reforma da Previdência (13/11/2019) e dos períodos de fator de especialidade informados
    (campo opcional "especialidade" do vínculo, anotado manualmente pelo usuário — PPP/LTCAT).
    Cada segmento tem fase (pré/pós-reforma) e fator homogêneos, para que o fator seja
    aplicado diretamente sobre os dias líquidos exatos do próprio segmento (sem estimativa
    proporcional). Retorna lista de (segmento_inicio, segmento_fim, fator, atividade_anos),
    em ordem cronológica; atividade_anos (15/20/25) só vem preenchido em segmento especial.
    """
    breakpoints = {dt_ini, dt_fim + timedelta(days=1)}
    if dt_ini < DATA_REFORMA <= dt_fim:
        breakpoints.add(DATA_REFORMA)
    periodos_validos = []
    for p in especialidade_periodos:
        p_ini = parse_date_br(p.get("inicio"))
        p_fim = parse_date_br(p.get("fim"))
        fator = p.get("fator")
        if not p_ini or not p_fim or not fator:
            continue
        p_ini_c = max(p_ini, dt_ini)
        p_fim_c = min(p_fim, dt_fim)
        if p_ini_c > p_fim_c:
            continue
        periodos_validos.append((p_ini_c, p_fim_c, fator, int(p.get("atividade_anos") or 25)))
        breakpoints.add(p_ini_c)
        breakpoints.add(p_fim_c + timedelta(days=1))
    pontos = sorted(b for b in breakpoints if dt_ini <= b <= dt_fim + timedelta(days=1))
    segmentos = []
    for a, b in zip(pontos, pontos[1:]):
        seg_ini, seg_fim = a, b - timedelta(days=1)
        fator_seg, atividade_seg = 1.0, None
        for p_ini, p_fim, fator, atividade_anos in periodos_validos:
            if p_ini <= seg_ini and seg_fim <= p_fim:
                fator_seg, atividade_seg = fator, atividade_anos
                break
        segmentos.append((seg_ini, seg_fim, fator_seg, atividade_seg))
    return segmentos

def _inicio_mes(d: date) -> date:
    return date(d.year, d.month, 1)

def _fim_mes(d: date) -> date:
    return date(d.year, d.month, monthrange(d.year, d.month)[1])

def _arredondar(x: float) -> int:
    """Arredondamento meio-para-cima, idêntico ao ROUND(x;0) da planilha para x >= 0."""
    return int(math.floor(x + 0.5))

# Indicadores de recolhimento no plano simplificado (Lei 8.212/91, art. 21, § 2º): 11% (LC 123) ou
# 5% (MEI). A competência conta para idade e carência, mas não para regra de tempo de
# contribuição sem a complementação do § 3º (marcar a remuneração com "complementada": true).
INDICADORES_PLANO_SIMPLIFICADO = {"IREC-LC123", "IREC-MEI"}


def _plano_simplificado(rem: Dict[str, Any]) -> bool:
    """Remuneração recolhida no plano simplificado e não complementada."""
    if rem.get("complementada"):
        return False
    tokens = {t.strip() for t in re.split(r"[,\s]+", rem.get("indicadores") or "") if t.strip()}
    return bool(tokens & INDICADORES_PLANO_SIMPLIFICADO)


def _e_salario_maternidade(v: Dict[str, Any]) -> bool:
    """Benefício de salário-maternidade (espécie 80), pela espécie ou pelo nome."""
    if v.get("origem") != "Benefício" and v.get("cod_recolhimento") != "12":
        return False
    return str(v.get("especie_beneficio") or "") == "80" or "MATERNIDADE" in (v.get("empregador") or "").upper()


def calcular_vinculos(vinculos: List[Dict[str, Any]], der_str: Optional[str] = None) -> Tuple[List[Dict[str, Any]], int, int, int]:
    """
    Apura o tempo de contribuição linha a linha, espelhando exatamente as fórmulas vivas da aba
    "Tempo de Contribuição" (a planilha recalcula sozinha; este cálculo só a reproduz para o
    terminal e para a análise das regras de transição).

    Cada vínculo vira uma ou mais linhas (segmentos cortados na Reforma e nos períodos de fator
    de especialidade), sempre a partir da data de início original, na ordem dos vínculos:
    - Mês cheio: linha com início após 12/11/2019 (qualquer categoria) ou categoria 05-10.
      Dias Brutos = 30 x competências; após a Reforma só contam competências com remuneração
      consolidada (soma dos vínculos, Tema 1070 STJ) >= salário mínimo.
    - Dias corridos (demais linhas pré-Reforma): Dias Brutos = Fim - Início + 1.
    - Cobertura da linha: o mês inteiro (dia 1 ao último dia) em mês cheio; Início a Fim em dias
      corridos.
    - Concomit.: em dias corridos, dias do período já cobertos por linhas anteriores; em mês cheio,
      para cada competência computada, a fração do mês já coberta por linhas anteriores x 30 (cada
      dia do mês vale 30/dias-do-mês). Assim uma competência nunca gera mais que 30 dias no total,
      inclusive no mês da Reforma e entre vínculos de categorias diferentes.
    - Dias Líquidos = arredondamento de (Dias Brutos - Concomit.) x Fator.
    - Salário-maternidade (B80) é tempo de contribuição por si (Decreto 3.048/99, art. 19-C): após a
      Reforma, os meses do benefício contam sem exigir remuneração >= salário mínimo.
    - Competência descartada (abaixo do mínimo) não cobre o mês: outro vínculo do mesmo mês ainda conta.
    - Plano simplificado (IREC-LC123, IREC-MEI): cada segmento informa em `dias_plano_simplificado`
      os dias líquidos dessas competências, que as regras de tempo de contribuição descontam
      (ver `apurar_plano_simplificado`).
    """
    der = parse_date_br(der_str) if der_str else None
    vinculos_calculados = []

    total_remun_global: Dict[str, float] = {}
    for v in vinculos:
        for r in v.get("remunerações", []):
            c_k = r["competencia"]
            total_remun_global[c_k] = total_remun_global.get(c_k, 0.0) + r["remuneracao"]

    def competencia_apta(d: date) -> bool:
        c_key = f"{d.month:02d}/{d.year}"
        if c_key not in total_remun_global:
            return False
        sm_val, _ = get_salario_minimo(c_key)
        return total_remun_global[c_key] >= sm_val

    dias_cobertos = set()
    # Dias cobertos por contribuição plena (fora do plano simplificado): um mês de MEI coberto
    # também por emprego ou salário-maternidade conta para as regras de tempo de contribuição,
    # qualquer que seja a ordem dos vínculos.
    dias_plenos = set()
    simplificado_por_segmento = []  # (segmento, fator, [(mês, parcela de dias), ...])
    total_dias_liquidos_geral = 0
    total_dias_pre_reforma = 0
    total_dias_pos_reforma = 0

    for v in vinculos:
        seq = v["seq"]
        emp = v["empregador"]
        cnpj = v["cnpj"]
        cod_rec = v.get("cod_recolhimento", "01")
        origem = v.get("origem", "CNIS")
        dt_ini_orig = parse_date_br(v.get("data_inicio"))
        dt_fim_orig = parse_date_br(v.get("data_fim"))
        ult_remun = v.get("ult_remun", "")
        obs_list = []

        # 1. Vínculo em aberto: a última remuneração do próprio CNIS prevalece sobre a DER, que é
        # só um corte operacional e não prova que ESTE vínculo seguiu ativo até ela.
        dt_fim = dt_fim_orig
        if not dt_fim_orig:
            if ult_remun:
                try:
                    m_u, y_u = [int(x) for x in ult_remun.split('/')]
                    dt_fim = date(y_u, m_u, monthrange(y_u, m_u)[1])
                    obs_list.append(f"Vínculo em aberto no CNIS; data fim fixada na última competência ({format_date_br(dt_fim)}).")
                except ValueError:
                    dt_fim = None
            if dt_fim is None and der:
                dt_fim = der
                obs_list.append(f"Vínculo em aberto no CNIS; data fim fixada na DER ({format_date_br(der)}).")
            if dt_fim is None:
                obs_list.append("Vínculo em aberto sem data fim, sem última remuneração e sem DER.")

        if not dt_ini_orig or not dt_fim or dt_fim < dt_ini_orig:
            vinculos_calculados.append({
                "seq": seq,
                "origem": origem,
                "empregador": emp,
                "cnpj": cnpj,
                "cod_recolhimento": cod_rec,
                "inicio": format_date_br(dt_ini_orig),
                "fim": format_date_br(dt_fim),
                "mes_cheio": "Não",
                "status": "Incompleto",
                "dias_brutos": 0,
                "concomitancia": 0,
                "dias_liquidos": 0,
                "segmentos": [],
                "amd": "0A 0M 0D",
                "carencia": "Não",
                "observacoes": "; ".join(obs_list) or "Período inválido ou incompleto."
            })
            continue

        dias_brutos = (dt_fim - dt_ini_orig).days + 1

        # 2. Linhas (segmentos) a partir do início original; a concomitância é descontada por linha.
        especialidade_periodos = v.get("especialidade") or []
        maternidade = _e_salario_maternidade(v)
        simplificadas = {r["competencia"] for r in v.get("remunerações", []) if _plano_simplificado(r)}
        segmentos_datas = _construir_segmentos_vinculo(dt_ini_orig, dt_fim, especialidade_periodos)

        dias_liquidos_vinculo = 0
        dias_pre_vinculo = 0
        dias_pos_vinculo = 0
        concomit_vinculo = 0.0
        segmentos_out = []

        for seg_ini, seg_fim, fator_informado, atividade_seg in segmentos_datas:
            tipo_seg = "pre" if seg_fim < DATA_REFORMA else "pos"
            especial = atividade_seg is not None
            # Art. 25, § 2º, da EC 103/2019 (constitucional — ADI 6309): conversão de tempo especial
            # em comum só até 12/11/2019. Depois disso o período segue especial, mas com fator 1.
            fator_seg = fator_informado if tipo_seg == "pre" else 1.0
            mes_cheio = seg_ini >= DATA_REFORMA or cod_rec in CODES_MES_CHEIO_PRE
            if mes_cheio:
                cob_ini, cob_fim = _inicio_mes(seg_ini), _fim_mes(seg_fim)
                meses = []
                d = cob_ini
                while d <= seg_fim:
                    meses.append(d)
                    d = _fim_mes(d) + timedelta(days=1)
                if seg_ini >= DATA_REFORMA and not maternidade:
                    computados = [m for m in meses if competencia_apta(m)]
                    descartados = len(meses) - len(computados)
                else:
                    computados, descartados = meses, 0
                bruto = 30 * len(computados)
                concomit = 0.0
                meses_simplificado = []
                for m in computados:
                    dim = monthrange(m.year, m.month)[1]
                    cobertos = sum(1 for k in range(dim) if (m + timedelta(days=k)) in dias_cobertos)
                    concomit += cobertos * 30 / dim
                    if f"{m.month:02d}/{m.year}" in simplificadas:
                        meses_simplificado.append((m, 30 - cobertos * 30 / dim))
                if tipo_seg == "pre":
                    obs_seg = f"Mês cheio pré-reforma ({len(computados)} competências a 30d) para categoria {cod_rec}."
                else:
                    obs_seg = f"{len(computados)} competência(s) a 30d pós-reforma."
                if descartados:
                    obs_seg += f" {descartados} competência(s) descartada(s) por remuneração total < Salário Mínimo."
            else:
                cob_ini, cob_fim = seg_ini, seg_fim
                bruto = (seg_fim - seg_ini).days + 1
                concomit = float(sum(1 for k in range(bruto) if (seg_ini + timedelta(days=k)) in dias_cobertos))
                meses_simplificado = []
                obs_seg = "Dias corridos (categoria não sujeita a mês cheio pré-reforma)."

            if bruto > 0 and concomit >= bruto:
                obs_seg += " Período integralmente abrangido por vínculo(s) anterior(es)."
            elif concomit > 0:
                obs_seg += " Concomitância com vínculo(s) anterior(es) descontada."
            if fator_seg != 1.0:
                obs_seg += f" Fator de especialidade {fator_seg} aplicado."
            elif especial and tipo_seg == "pos":
                obs_seg += " Tempo especial pós-reforma, sem conversão (art. 25, § 2º, EC 103/2019)."

            # Competências de carência: mês com vínculo antes da Reforma; depois, só a competência apta.
            carencia_seg = [f"{m.month:02d}/{m.year}" for m in computados] if mes_cheio else \
                sorted({f"{(seg_ini + timedelta(days=k)).month:02d}/{(seg_ini + timedelta(days=k)).year}" for k in range(bruto)})

            if maternidade and tipo_seg == "pos":
                obs_seg += " Salário-maternidade: conta sem remuneração (Decreto 3.048/99, art. 19-C)."
            liquido = _arredondar((bruto - concomit) * fator_seg)
            if mes_cheio:
                # Só os meses computados cobrem o calendário: competência descartada não gera tempo.
                meses_simpl = {m for m, _ in meses_simplificado}
                for m in computados:
                    for k in range(monthrange(m.year, m.month)[1]):
                        dias_cobertos.add(m + timedelta(days=k))
                        if m not in meses_simpl:
                            dias_plenos.add(m + timedelta(days=k))
            else:
                for k in range((cob_fim - cob_ini).days + 1):
                    dias_cobertos.add(cob_ini + timedelta(days=k))
                    dias_plenos.add(cob_ini + timedelta(days=k))

            dias_liquidos_vinculo += liquido
            concomit_vinculo += concomit
            if tipo_seg == "pre":
                dias_pre_vinculo += liquido
            else:
                dias_pos_vinculo += liquido

            seg_out = {
                "inicio": format_date_br(seg_ini),
                "fim": format_date_br(seg_fim),
                "tipo": tipo_seg,
                "mes_cheio": "Sim" if mes_cheio else "Não",
                "fator": fator_seg,
                "especial": especial,
                "atividade_anos": atividade_seg,
                "dias_brutos_segmento": bruto,
                "concomitancia": concomit,
                "dias_liquidos": liquido,
                "dias_simples": _arredondar(bruto - concomit),
                "dias_plano_simplificado": 0,  # apurado depois do laço (ver dias_plenos)
                "competencias_carencia": carencia_seg,
                "observacoes": obs_seg,
            }
            segmentos_out.append(seg_out)
            if meses_simplificado:
                simplificado_por_segmento.append((seg_out, fator_seg, meses_simplificado))

        if dias_pre_vinculo > 0 and dias_pos_vinculo > 0:
            mes_cheio_status = "Parcial"
        elif dias_pos_vinculo > 0:
            mes_cheio_status = "Sim"
        else:
            mes_cheio_status = "Sim" if cod_rec in CODES_MES_CHEIO_PRE else "Não"

        total_dias_liquidos_geral += dias_liquidos_vinculo
        total_dias_pre_reforma += dias_pre_vinculo
        total_dias_pos_reforma += dias_pos_vinculo

        if any(s["fator"] != 1.0 for s in segmentos_out):
            obs_list.append("Fator de especialidade aplicado em ao menos um segmento — ver detalhamento por segmento na aba Tempo de Contribuição.")

        vinculos_calculados.append({
            "seq": seq,
            "origem": origem,
            "empregador": emp,
            "cnpj": cnpj,
            "cod_recolhimento": cod_rec,
            "inicio": format_date_br(dt_ini_orig),
            "fim": format_date_br(dt_fim),
            "mes_cheio": mes_cheio_status,
            "status": "Encerrado" if dt_fim_orig else "Ativo",
            "dias_brutos": dias_brutos,
            "concomitancia": _arredondar(concomit_vinculo),
            "dias_liquidos": dias_liquidos_vinculo,
            "segmentos": segmentos_out,
            "amd": dias_para_amd(dias_liquidos_vinculo),
            "carencia": "Sim",
            "conta_sem_remuneracao": maternidade,
            "observacoes": "; ".join(obs_list)
        })

    # Plano simplificado: a parcela de cada mês que nenhum vínculo pleno cobre (em qualquer ordem).
    for seg_out, fator_seg, meses_simplificado in simplificado_por_segmento:
        dias = 0.0
        for m, parcela in meses_simplificado:
            dim = monthrange(m.year, m.month)[1]
            plenos = sum(1 for k in range(dim) if (m + timedelta(days=k)) in dias_plenos)
            dias += max(0.0, min(parcela, (dim - plenos) * 30 / dim))
        seg_out["dias_plano_simplificado"] = _arredondar(dias * fator_seg)
        if seg_out["dias_plano_simplificado"]:
            seg_out["observacoes"] += (f" {seg_out['dias_plano_simplificado']} dia(s) no plano simplificado "
                                       f"(IREC-LC123/IREC-MEI): contam para idade e carência, não para regra de "
                                       f"tempo de contribuição sem complementação.")

    return vinculos_calculados, total_dias_liquidos_geral, total_dias_pre_reforma, total_dias_pos_reforma

def apurar_plano_simplificado(vinculos_calc: List[Dict[str, Any]]) -> Tuple[int, int]:
    """Dias líquidos no plano simplificado sem complementação: (total, até 12/11/2019).

    Valem para aposentadoria por idade e carência; as regras de tempo de contribuição (pontos,
    idade progressiva, pedágios) os descontam (Lei 8.212/91, art. 21, §§ 2º e 3º).
    """
    total = pre = 0
    for v in vinculos_calc:
        for s in v.get("segmentos", []):
            d = s.get("dias_plano_simplificado", 0)
            total += d
            if s.get("tipo") == "pre":
                pre += d
    return total, pre


def filiado_antes_da_reforma(vinculos_calc: List[Dict[str, Any]]) -> bool:
    """Algum vínculo começou antes de 13/11/2019 (define a regra de idade: art. 18 ou art. 19)."""
    return any((parse_date_br(v.get("inicio")) or DATA_REFORMA) < DATA_REFORMA for v in vinculos_calc)


def apurar_carencia(vinculos_calc: List[Dict[str, Any]]) -> int:
    """
    Carência = número de competências distintas com contribuição válida (concomitância conta 1 vez).
    Antes da Reforma, todo mês com vínculo; depois, só a competência apta (>= salário mínimo).
    Nunca usa dias convertidos por fator de especialidade (carência não admite conversão).
    """
    competencias = set()
    for v in vinculos_calc:
        for s in v.get("segmentos", []):
            competencias.update(s.get("competencias_carencia", []))
    return len(competencias)

def apurar_tempo_especial(vinculos_calc: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Tempo especial efetivo (sem fator de conversão) dos segmentos anotados no campo "especialidade",
    data em que o tempo exigido da atividade (15/20/25 anos x 365 dias) foi atingido e, se ainda não
    foi, previsão assumindo exposição especial continuada no vínculo ativo (mês cheio de 30 dias).
    Retorna None se nenhum segmento for especial.
    """
    especiais = []
    for v in vinculos_calc:
        for s in v.get("segmentos", []):
            if s.get("especial"):
                especiais.append((parse_date_br(s["inicio"]), parse_date_br(s["fim"]), s, v))
    if not especiais:
        return None
    especiais.sort(key=lambda x: x[0])

    atividades = sorted({s["atividade_anos"] for _, _, s, _ in especiais})
    atividade_anos = max(atividades)
    dias_exigidos = atividade_anos * 365
    dias_pre = sum(s["dias_simples"] for _, _, s, _ in especiais if s["tipo"] == "pre")
    dias_pos = sum(s["dias_simples"] for _, _, s, _ in especiais if s["tipo"] == "pos")
    dias_total = dias_pre + dias_pos
    dias_simples_geral = sum(s["dias_simples"] for v in vinculos_calc for s in v.get("segmentos", []))

    data_atingida, projetada = None, False
    acumulado = 0
    for seg_ini, seg_fim, s, _ in especiais:
        dias_seg = s["dias_simples"]
        if dias_seg > 0 and acumulado + dias_seg >= dias_exigidos:
            vao = (seg_fim - seg_ini).days + 1
            data_atingida = seg_ini + timedelta(days=math.ceil((dias_exigidos - acumulado) * vao / dias_seg) - 1)
            break
        acumulado += dias_seg

    ultimo_ini, ultimo_fim, _, ultimo_v = especiais[-1]
    em_curso = ultimo_v["status"] == "Ativo" and ultimo_v["fim"] == format_date_br(ultimo_fim)
    if data_atingida is None and em_curso:
        data_atingida = _add_months(ultimo_fim, math.ceil((dias_exigidos - dias_total) / 30.0))
        projetada = True

    return {
        "atividade_anos": atividade_anos,
        "atividades": atividades,
        "dias_exigidos": dias_exigidos,
        "dias_pre": dias_pre,
        "dias_pos": dias_pos,
        "dias_total": dias_total,
        "dias_simples_geral": dias_simples_geral,
        "data_atingida": data_atingida,
        "projetada": projetada,
        "em_curso": em_curso,
    }

def analisar_aposentadoria_especial(sexo: str, der: date, tempo_especial: Dict[str, Any], carencia: int,
                                    total_dias_geral: int, media_pbc: Optional[float] = None) -> Dict[str, Any]:
    """
    Aposentadoria especial do art. 19, § 1º, I, da EC 103/2019 sem idade mínima (inconstitucional pela
    ADI 6309): tempo especial exigido da atividade + carência 180. RMI pelo art. 26, § 2º, IV (constitucional):
    60% + 2% por ano completo de tempo de contribuição acima de 20 anos — acima de 15 anos para mulher
    ou atividade de 15 anos (art. 26, § 5º). O coeficiente usa o tempo simples (sem conversão);
    a variante com o acréscimo da conversão pré-reforma vai na observação, como tese.
    """
    te = tempo_especial
    anos = te["atividade_anos"]
    base = 15 if (sexo == "F" or anos == 15) else 20
    coef = 0.6 + max(0, (te["dias_simples_geral"] // 365) - base) * 0.02
    coef_conv = 0.6 + max(0, (total_dias_geral // 365) - base) * 0.02
    data = te["data_atingida"]
    cumprido = data is not None and not te["projetada"] and data <= der and carencia >= 180

    if data is None:
        data_txt = "Tempo especial insuficiente e sem exposição especial em curso — sem previsão."
    elif te["projetada"]:
        data_txt = f"Previsão (exposição especial continuada no vínculo ativo, mês cheio): ≈ {format_date_br(data)}."
    else:
        data_txt = f"{anos} anos especiais atingidos em ≈ {format_date_br(data)}."

    obs = []
    if media_pbc is not None and coef_conv != coef:
        obs.append(f"Tese — coeficiente com o acréscimo da conversão pré-reforma ({total_dias_geral // 365}a): "
                   f"{coef_conv*100:.0f}% → R$ {format_currency_br(media_pbc * coef_conv)}.")
    if len(te["atividades"]) > 1:
        obs.append(f"Atividades de {'/'.join(map(str, te['atividades']))} anos somadas sem conversão entre si; "
                   f"usado o requisito de {anos} anos — revisar.")
    obs.append("Tema 709/STF: pagamento suspenso se o segurado permanecer ou retornar à atividade nociva.")
    obs.append("Conferir modulação de efeitos da ADI 6309. Regra de pontos do art. 21 (transição) não modelada.")

    return {
        "regra": "Aposentadoria Especial (art. 19, § 1º, I — sem idade mínima, ADI 6309)",
        "requisitos": f"{anos} anos de efetiva exposição a agentes nocivos (sem conversão) + carência 180. Idade mínima afastada pela ADI 6309.",
        "situacao": "Elegível" if cumprido else "Não elegível",
        "detalhe": (f"Tempo especial: {dias_para_amd(te['dias_total'])} ({te['dias_total']} dias; pré-reforma {dias_para_amd(te['dias_pre'])}, "
                    f"pós-reforma {dias_para_amd(te['dias_pos'])}) | Exigido: {anos}a ({te['dias_exigidos']} dias) | "
                    f"Carência: {carencia} | TC simples: {dias_para_amd(te['dias_simples_geral'])}"),
        "coeficiente": f"{coef*100:.0f}% da média (60% + 2%/ano completo de TC simples acima de {base}a — art. 26, § 2º, IV{' e § 5º' if base == 15 else ''}).",
        "implementado": True,
        "observacao": " ".join(obs),
        "data_cumprimento": data,
        "data_cumprimento_txt": data_txt,
        "ja_cumprido": cumprido,
        "rmi_estimada": media_pbc * coef if media_pbc is not None else None,
    }

def _pontos_minimos_ec103(ano_der: int, sexo: str) -> int:
    """Tabela progressiva de pontos (art. 15, EC 103/2019). Mulher: 86 (2019) -> 100 (2033+). Homem: 96 (2019) -> 105 (2028+)."""
    if sexo == "F":
        return min(100, 86 + max(0, ano_der - 2019))
    return min(105, 96 + max(0, ano_der - 2019))

def _idade_minima_progressiva_ec103(ano_der: int, sexo: str) -> float:
    """Idade mínima progressiva da regra de transição por idade (+6 meses/ano). Mulher: 56 (2019) -> 62. Homem: 61 (2019) -> 65."""
    if sexo == "F":
        return min(62.0, 56.0 + max(0, ano_der - 2019) * 0.5)
    return min(65.0, 61.0 + max(0, ano_der - 2019) * 0.5)

def calcular_fator_previdenciario(tempo_contrib_anos: float, idade_anos: float, expectativa_sobrevida_anos: float, aliquota: float = 0.31) -> float:
    """Fator previdenciário (Lei 9.876/1999, art. 7º), usado no Pedágio de 50% da EC 103/2019."""
    tc_a = tempo_contrib_anos * aliquota
    return (tc_a / expectativa_sobrevida_anos) * (1 + ((idade_anos + tc_a) / 100))

def _add_months(d: date, months: int) -> date:
    """Soma meses corridos a uma data, ajustando o dia ao último dia do mês de destino se necessário."""
    m = d.month - 1 + months
    y = d.year + m // 12
    m = m % 12 + 1
    day = min(d.day, monthrange(y, m)[1])
    return date(y, m, day)

def _projetar_data_por_tempo(der: date, tempo_atual_anos: float, tempo_necessario_anos: float) -> Tuple[date, bool]:
    """
    Projeta a data em que o tempo de contribuição necessário será atingido, assumindo
    contribuição ordinária continuada a partir da DER (mês cheio pós-EC103, 30 dias/mês
    por competência) — premissa confirmada com o usuário; ajustável manualmente depois.
    Retorna (data_projetada, ja_cumprido_na_der).
    """
    if tempo_atual_anos >= tempo_necessario_anos:
        return der, True
    dias_faltantes = (tempo_necessario_anos - tempo_atual_anos) * 365.0
    meses_faltantes = math.ceil(dias_faltantes / 30.0)
    return _add_months(der, meses_faltantes), False

def _data_idade_minima(data_nascimento: date, idade_min_anos: float) -> date:
    """Data de calendário em que o segurado atinge a idade mínima informada (em anos, com frações de 0,5 = 6 meses)."""
    total_meses = round(idade_min_anos * 12)
    return _add_months(data_nascimento, total_meses)

def _data_cumprimento_regra(der: date, data_nascimento: date, tempo_atual_anos: float, tempo_necessario_anos: float,
                              idade_min_anos: Optional[float] = None) -> date:
    """Data de cumprimento da regra = a mais tardia entre a projeção de tempo e a data de idade mínima (se houver)."""
    data_tempo, _ = _projetar_data_por_tempo(der, tempo_atual_anos, tempo_necessario_anos)
    if idade_min_anos is not None:
        data_idade = _data_idade_minima(data_nascimento, idade_min_anos)
        return max(data_tempo, data_idade)
    return data_tempo

def _coeficiente_ec103(anos_completos: int, sexo: str) -> float:
    """60% + 2% por ano completo de contribuição acima de 20 anos (homem) ou 15 anos (mulher).

    EC 103/2019, art. 26, § 2º (regra geral) e § 5º (para a mulher filiada ao RGPS, o acréscimo
    começa acima de 15 anos). Vale para pontos, idade progressiva, idade e regra permanente
    (Decreto 3.048/1999, arts. 188-H, § 3º, 188-I, § 4º, e 188-J, § 3º).
    """
    base = 15 if sexo == "F" else 20
    return 0.6 + max(0, anos_completos - base) * 0.02


def _idade_em(data_nascimento: date, d: date) -> float:
    """Idade em anos (fração pelo ano de 365,25 dias), como no restante do motor."""
    return (d - data_nascimento).days / 365.25


def _tempo_em(der: date, tempo_der_anos: float, d: date) -> float:
    """Tempo projetado: contribuição continuada a partir da DER, 30 dias por competência (mês cheio)."""
    meses = (d.year - der.year) * 12 + (d.month - der.month)
    return tempo_der_anos + max(0, meses) * 30 / 365.0


def _projetar_pontos(der: date, data_nascimento: date, tempo_der_anos: float, tempo_min: float, sexo: str,
                     limite_meses: int = 12 * 80) -> Optional[date]:
    """Primeira data (mês a mês a partir da DER) com pontos >= mínimo DO ANO dessa data e tempo mínimo.

    A tabela do art. 15 sobe 1 ponto por ano (mulher até 100 em 2033; homem até 105 em 2028): a
    projeção usa o requisito do ano em que a data cai, não o do ano da DER.
    """
    for m in range(limite_meses + 1):
        d = _add_months(der, m)
        tempo = _tempo_em(der, tempo_der_anos, d)
        if tempo >= tempo_min and _idade_em(data_nascimento, d) + tempo >= _pontos_minimos_ec103(d.year, sexo):
            return d
    return None


def _projetar_idade_progressiva(der: date, data_nascimento: date, tempo_der_anos: float, tempo_min: float,
                                sexo: str, limite_anos: int = 80) -> Optional[date]:
    """Primeira data com a idade mínima DO ANO dessa data (art. 16, +6 meses/ano) e o tempo mínimo.

    Ano a ano: a data mais cedo no ano Y é a mais tardia entre o aniversário da idade exigida em Y,
    o 1º de janeiro de Y, a DER e a data em que o tempo mínimo é atingido; vale se cair em Y.
    """
    data_tempo, _ = _projetar_data_por_tempo(der, tempo_der_anos, tempo_min)
    for ano in range(der.year, der.year + limite_anos + 1):
        data_idade = _data_idade_minima(data_nascimento, _idade_minima_progressiva_ec103(ano, sexo))
        d = max(data_idade, date(ano, 1, 1), der, data_tempo)
        if d.year == ano:
            return d
    return None


def analisar_transicoes_ec103(sexo: str, data_nascimento: date, der: date, total_dias_geral: int,
                                total_dias_pre_reforma: int, expectativa_sobrevida: Optional[float] = None,
                                media_pbc: Optional[float] = None, dias_plano_simplificado: int = 0,
                                dias_plano_simplificado_pre: int = 0,
                                filiado_antes_reforma: bool = True) -> List[Dict[str, Any]]:
    """
    Elegibilidade, data de cumprimento e coeficiente nas regras da EC 103/2019: pontos (art. 15),
    idade progressiva (art. 16), pedágio de 50% (art. 17), pedágio de 100% (art. 20) e a regra de
    idade — art. 18 (transição) para quem se filiou antes de 13/11/2019; art. 19 (permanente) para
    quem se filiou depois. Cada resultado traz `id` estável: pontos, idade_progressiva, pedagio50,
    pedagio100, idade.

    - Tempo das regras de tempo de contribuição (pontos, idade progressiva, pedágios) = tempo total
      menos o plano simplificado sem complementação (Lei 8.212/91, art. 21, §§ 2º e 3º). A regra de
      idade usa o tempo total.
    - Coeficiente (art. 26, §§ 2º e 5º): 60% + 2% por ano completo acima de 20 anos (homem) ou 15
      (mulher); só o pedágio de 100% paga 100% da média (art. 26, § 3º, I); o pedágio de 50% usa o
      fator previdenciário (art. 17, parágrafo único).
    - Projeção: contribuição continuada a partir da DER, com o requisito de pontos ou de idade do
      ano em que a data cai (as tabelas sobem até 100/105 pontos e 62/65 anos).

    ATENÇÃO — uso jurídico: conferir os dispositivos com o texto oficial antes de usar em peça.
    """
    idade_der_anos = _idade_em(data_nascimento, der)
    tempo_total_anos = total_dias_geral / 365.0
    dias_tc = max(0, total_dias_geral - dias_plano_simplificado)
    dias_tc_pre = max(0, total_dias_pre_reforma - dias_plano_simplificado_pre)
    tempo_tc_anos = dias_tc / 365.0
    tempo_ate_reforma_anos = dias_tc_pre / 365.0
    ano_der = der.year
    base_coef = 15 if sexo == "F" else 20
    txt_simplificado = (f" Desconta {dias_plano_simplificado} dia(s) do plano simplificado sem complementação "
                        f"(Lei 8.212/91, art. 21, § 3º)." if dias_plano_simplificado else "")
    obs_coef_futuro = ("Coeficiente calculado com o tempo da DER; na data projetada o tempo será maior "
                       "e o coeficiente também.")

    resultados = []

    # 1. Regra de Pontos (art. 15)
    tempo_min = 30.0 if sexo == "F" else 35.0
    pontos_min = _pontos_minimos_ec103(ano_der, sexo)
    pontos_apurados = idade_der_anos + tempo_tc_anos
    elegivel = tempo_tc_anos >= tempo_min and pontos_apurados >= pontos_min
    data_cumprimento_pontos = der if elegivel else _projetar_pontos(der, data_nascimento, tempo_tc_anos, tempo_min, sexo)
    coef_pontos = _coeficiente_ec103(math.floor(tempo_tc_anos), sexo)
    resultados.append({
        "id": "pontos",
        "regra": "Regra de Pontos (art. 15)",
        "requisitos": f"Tempo mín. {tempo_min:.0f} anos + {pontos_min} pontos (idade + tempo) em {ano_der}; "
                      f"a pontuação sobe 1 por ano até {100 if sexo == 'F' else 105}. Carência 180.",
        "situacao": "Elegível" if elegivel else "Não elegível",
        "detalhe": f"Tempo apurado: {tempo_tc_anos:.2f}a | Pontos apurados: {pontos_apurados:.2f} (mín. {pontos_min})",
        "coeficiente": f"{coef_pontos*100:.0f}% da média (60% + 2%/ano completo acima de {base_coef}a — art. 26, § 2º"
                       f"{' e § 5º' if sexo == 'F' else ''}).",
        "implementado": True,
        "observacao": ("Carência (180 contribuições) deve ser conferida no KPI 'Carência (competências)'."
                       + txt_simplificado + ("" if elegivel else " " + obs_coef_futuro)),
        "data_cumprimento": data_cumprimento_pontos,
        "ja_cumprido": elegivel,
        "rmi_estimada": media_pbc * coef_pontos if media_pbc is not None else None,
    })

    # 2. Pedágio de 50% (art. 17)
    faltante_reforma = max(0.0, tempo_min - tempo_ate_reforma_anos)
    aplicavel_pedagio50 = 0.0 < faltante_reforma < 2.0
    tempo_necessario_50 = tempo_ate_reforma_anos + faltante_reforma * 1.5
    if not aplicavel_pedagio50:
        situacao_50 = "Não aplicável (em 13/11/2019 já tinha o tempo mínimo ou faltavam 2 anos ou mais)"
    elif tempo_tc_anos >= tempo_necessario_50:
        situacao_50 = "Elegível"
    else:
        situacao_50 = "Regra aplicável, tempo ainda não atingido"
    if not aplicavel_pedagio50:
        coef_50 = "Não aplicável — a regra não incide sobre este segurado (ver Situação)."
        implementado_50 = True
        rmi_50 = None
    elif expectativa_sobrevida:
        fp = calcular_fator_previdenciario(tempo_tc_anos, idade_der_anos, expectativa_sobrevida)
        coef_50 = f"Fator previdenciário calculado: {fp:.4f} (Es={expectativa_sobrevida}a). RMI = média x fator, de aplicação obrigatória (Decreto 3.048/99, art. 188-K, §§ 2º e 3º)."
        implementado_50 = True
        rmi_50 = media_pbc * fp if media_pbc is not None else None
    else:
        coef_50 = "RMI pendente — depende do fator previdenciário (expectativa de sobrevida IBGE do ano/idade da DER). Informe via --expectativa-sobrevida <anos>."
        implementado_50 = False
        rmi_50 = None
    if aplicavel_pedagio50:
        data_cumprimento_50, ja_50 = _projetar_data_por_tempo(der, tempo_tc_anos, tempo_necessario_50)
    else:
        data_cumprimento_50, ja_50 = None, False
    resultados.append({
        "id": "pedagio50",
        "regra": "Pedágio de 50% (art. 17)",
        "requisitos": f"Só se aplica a quem, em 13/11/2019, tinha menos de 2 anos faltantes p/ completar {tempo_min:.0f}a. Tempo exigido = tempo cumprido + 1,5x tempo faltante nessa data. Carência 180.",
        "situacao": situacao_50,
        "detalhe": f"Tempo até 12/11/2019: {tempo_ate_reforma_anos:.2f}a | Faltante nessa data: {faltante_reforma:.2f}a | Tempo exigido: {tempo_necessario_50:.2f}a | Tempo apurado: {tempo_tc_anos:.2f}a",
        "coeficiente": coef_50,
        "implementado": implementado_50,
        "observacao": "Enquadramento (faltante < 2 anos em 13/11/2019) exige revisão humana antes de uso formal." + txt_simplificado,
        "data_cumprimento": data_cumprimento_50,
        "ja_cumprido": ja_50,
        "rmi_estimada": rmi_50,
    })

    # 3. Pedágio de 100% (art. 20) — único com 100% da média (art. 26, § 3º, I)
    idade_min_100 = 57.0 if sexo == "F" else 60.0
    tempo_necessario_100 = tempo_ate_reforma_anos + 2 * faltante_reforma
    elegivel_100 = idade_der_anos >= idade_min_100 and tempo_tc_anos >= tempo_necessario_100
    data_cumprimento_100 = _data_cumprimento_regra(der, data_nascimento, tempo_tc_anos, tempo_necessario_100, idade_min_100)
    resultados.append({
        "id": "pedagio100",
        "regra": "Pedágio de 100% (art. 20)",
        "requisitos": f"Idade mín. {idade_min_100:.0f}a + pedágio de 100% sobre o tempo faltante em 13/11/2019 p/ completar {tempo_min:.0f}a + carência 180.",
        "situacao": "Elegível" if elegivel_100 else "Não elegível",
        "detalhe": f"Idade na DER: {idade_der_anos:.2f}a (mín. {idade_min_100:.0f}a) | Tempo exigido: {tempo_necessario_100:.2f}a | Tempo apurado: {tempo_tc_anos:.2f}a",
        "coeficiente": "100% da média aritmética simples (art. 26, § 3º, I), sem fator previdenciário.",
        "implementado": True,
        "observacao": txt_simplificado.strip(),
        "data_cumprimento": data_cumprimento_100,
        "ja_cumprido": elegivel_100,
        "rmi_estimada": media_pbc if media_pbc is not None else None,
    })

    # 4. Idade Mínima Progressiva (art. 16)
    idade_min_prog = _idade_minima_progressiva_ec103(ano_der, sexo)
    elegivel_prog = idade_der_anos >= idade_min_prog and tempo_tc_anos >= tempo_min
    coef_prog = _coeficiente_ec103(math.floor(tempo_tc_anos), sexo)
    data_cumprimento_prog = der if elegivel_prog else _projetar_idade_progressiva(der, data_nascimento, tempo_tc_anos, tempo_min, sexo)
    resultados.append({
        "id": "idade_progressiva",
        "regra": "Idade Mínima Progressiva (art. 16)",
        "requisitos": f"Idade mín. {idade_min_prog:.1f}a em {ano_der} (sobe 6 meses por ano até {62 if sexo == 'F' else 65}a) + tempo mín. {tempo_min:.0f}a + carência 180.",
        "situacao": "Elegível" if elegivel_prog else "Não elegível",
        "detalhe": f"Idade na DER: {idade_der_anos:.2f}a (mín. {idade_min_prog:.1f}a) | Tempo apurado: {tempo_tc_anos:.2f}a (mín. {tempo_min:.0f}a)",
        "coeficiente": f"{coef_prog*100:.0f}% da média (60% + 2%/ano completo acima de {base_coef}a — art. 26, § 2º"
                       f"{' e § 5º' if sexo == 'F' else ''}).",
        "implementado": True,
        "observacao": (txt_simplificado + ("" if elegivel_prog else " " + obs_coef_futuro)).strip(),
        "data_cumprimento": data_cumprimento_prog,
        "ja_cumprido": elegivel_prog,
        "rmi_estimada": media_pbc * coef_prog if media_pbc is not None else None,
    })

    # 5. Idade: art. 18 (transição, filiado até 12/11/2019) ou art. 19 (permanente, filiado depois).
    #    Conta o tempo total, inclusive o plano simplificado.
    idade_min_ord = 62.0 if sexo == "F" else 65.0
    if filiado_antes_reforma:
        tempo_min_ord = 15.0
        nome_ord = "Aposentadoria por Idade — transição (art. 18)"
        base_legal = "art. 18 da EC 103/2019 (filiado ao RGPS até 12/11/2019)"
    else:
        tempo_min_ord = 15.0 if sexo == "F" else 20.0
        nome_ord = "Aposentadoria por Idade — regra permanente (art. 19)"
        base_legal = "art. 19 da EC 103/2019 (filiado após 13/11/2019)"
    elegivel_ord = idade_der_anos >= idade_min_ord and tempo_total_anos >= tempo_min_ord
    coef_ord = _coeficiente_ec103(math.floor(tempo_total_anos), sexo)
    data_cumprimento_ord = _data_cumprimento_regra(der, data_nascimento, tempo_total_anos, tempo_min_ord, idade_min_ord)
    resultados.append({
        "id": "idade",
        "regra": nome_ord,
        "requisitos": f"Idade mín. {idade_min_ord:.0f}a + tempo mín. {tempo_min_ord:.0f}a + carência 180 ({base_legal}).",
        "situacao": "Elegível" if elegivel_ord else "Não elegível",
        "detalhe": f"Idade na DER: {idade_der_anos:.2f}a (mín. {idade_min_ord:.0f}a) | Tempo apurado: {tempo_total_anos:.2f}a (mín. {tempo_min_ord:.0f}a)",
        "coeficiente": f"{coef_ord*100:.0f}% da média (60% + 2%/ano completo acima de {base_coef}a — art. 26, § 2º"
                       f"{' e § 5º' if sexo == 'F' else ''}).",
        "implementado": True,
        "observacao": ("Conta o tempo do plano simplificado." if dias_plano_simplificado else "")
                      + ("" if elegivel_ord else (" " if dias_plano_simplificado else "") + obs_coef_futuro),
        "data_cumprimento": data_cumprimento_ord,
        "ja_cumprido": elegivel_ord,
        "rmi_estimada": media_pbc * coef_ord if media_pbc is not None else None,
    })

    return resultados

def calcular_valores(vinculos: List[Dict[str, Any]], tabela_mps: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Processa todos os salários de contribuição das competências dos vínculos:
    1. Agrupa por competência (MM/AAAA) somando fontes concomitantes (Tema 1070 STJ).
    2. Aplica limitação ao Teto do RGPS nas competências a partir de 07/1994.
    3. Multiplica pelo índice de atualização monetária oficial do MPS.
    """
    fatores = tabela_mps.get("fatores", {})

    comp_map: Dict[str, List[Dict[str, Any]]] = {}
    for v in vinculos:
        seq = v["seq"]
        emp = v["empregador"]
        cod_rec = v.get("cod_recolhimento", "01")
        for r in v.get("remunerações", []):
            comp = r["competencia"]
            if comp not in comp_map:
                comp_map[comp] = []
            comp_map[comp].append({
                "seq": seq,
                "empregador": emp,
                "cod_rec": cod_rec,
                "remuneracao": r["remuneracao"],
                "indicadores": r.get("indicadores", "")
            })

    def comp_sort_key(c: str) -> Tuple[int, int]:
        m, y = [int(x) for x in c.split('/')]
        return y, m

    competencias_ordenadas = sorted(comp_map.keys(), key=comp_sort_key)
    linhas_valores = []

    for comp in competencias_ordenadas:
        itens = comp_map[comp]
        seqs_str = ", ".join(sorted(set(str(it["seq"]) for it in itens)))
        emps_str = " + ".join(dict.fromkeys(it["empregador"] for it in itens))
        cods_str = ", ".join(sorted(set(str(it["cod_rec"]) for it in itens)))
        ind_set: set = set()
        for it in itens:
            val = it["indicadores"]
            if isinstance(val, list):
                ind_set.update(val)
            else:
                ind_set.add(val)
        ind_str = ", ".join(sorted(filter(None, ind_set)))

        val_total_orig = sum(it["remuneracao"] for it in itens)
        sm_val, moeda = get_salario_minimo(comp)
        teto_val, _ = get_teto_rgps(comp)

        m_c, y_c = [int(x) for x in comp.split('/')]
        dt_comp = date(y_c, m_c, 1)

        rel_sm_str = f"{val_total_orig / sm_val:.2f}x S.M." if sm_val > 0 else "-"

        val_base_rmi = val_total_orig
        # S.M./teto não confirmados em fonte externa aparecem na própria linha, nunca em silêncio
        obs_comp = avisos_competencia(comp)
        if len(itens) > 1:
            obs_comp.append(f"Concomitância: {len(itens)} vínculos somados (Tema 1070 STJ)")

        if dt_comp >= date(1994, 7, 1) and teto_val > 0:
            if val_total_orig > teto_val:
                val_base_rmi = teto_val
                excesso = val_total_orig - teto_val
                obs_comp.append(f"Limitado ao Teto RGPS (Excesso: R$ {format_currency_br(excesso)})")

        if dt_comp >= date(1994, 7, 1):
            fator = fatores.get(comp)
            if fator is not None:
                fator_str = f"{fator:.6f}"
                val_atualizado = val_base_rmi * fator
                val_atualizado_str = format_currency_br(val_atualizado)
            else:
                fator_str = "1,000000"
                val_atualizado = val_base_rmi
                val_atualizado_str = format_currency_br(val_base_rmi)
        else:
            fator_str = "N/A"
            val_atualizado = 0.0
            val_atualizado_str = "N/A"

        if dt_comp >= date(2019, 11, 1):
            conta_contrib = "Sim" if val_total_orig >= sm_val else "Não (abaixo do S.M.)"
        else:
            conta_contrib = "Sim"

        # conta_rmi depende só da data (>= 07/1994) — a comparação com o SM (conta_contrib)
        # é teste de aptidão para tempo (mês cheio, só cabível >= 11/2019) e NÃO deve excluir
        # a competência do PBC/RMI; abaixo do SM, o valor real ainda compõe a média (art. 29,
        # Lei 8.213/91). Bug corrigido: antes, conta_rmi herdava a reprovação de conta_contrib
        # e removia a competência inteira da soma/contagem do PBC.
        conta_rmi = "Sim" if dt_comp >= date(1994, 7, 1) else "Não"

        if conta_contrib.startswith("Não") and len(itens) == 1:
            obs_comp.append("Abaixo do S.M. sem concomitância no mesmo mês para complementação (Tema 1070 STJ)")

        linhas_valores.append({
            "seq": seqs_str,
            "competencia": comp,
            "data_comp": dt_comp,
            "empregador": emps_str,
            "cod_recolhimento": cods_str,
            "remuneracao_orig_str": f"{moeda} {format_currency_br(val_total_orig)}",
            "remuneracao_float": val_total_orig,
            "salario_minimo_str": f"{moeda} {format_currency_br(sm_val)}",
            "salario_minimo_float": sm_val,
            "teto_rgps_str": f"{moeda} {format_currency_br(teto_val)}" if teto_val > 0 else "-",
            "teto_rgps_float": teto_val,
            "salario_base_pbc_float": val_base_rmi,
            "relacao_sm": rel_sm_str,
            "fator_correcao": fator_str,
            "fator_correcao_float": float(fator_str.replace(",", ".")) if fator_str != "N/A" else None,
            "valor_atualizado": val_atualizado_str,
            "valor_atualizado_float": val_atualizado,
            "conta_contribuicao": conta_contrib,
            "conta_rmi": conta_rmi,
            "indicadores": ind_str,
            "observacoes": "; ".join(obs_comp) or ("Apto" if conta_rmi == "Sim" else "Anterior ao PBC")
        })

    return linhas_valores

def gerar_planilha_excel(filiado: Dict[str, Any], vinculos_calc: List[Dict[str, Any]], valores_calc: List[Dict[str, Any]], tabela_mps: Dict[str, Any], out_path: str,
                          ec103_transicao: bool = False, sexo: Optional[str] = None, total_dias_pre: int = 0, total_dias_pos: int = 0,
                          expectativa_sobrevida: Optional[float] = None, der_str: Optional[str] = None):
    """
    Gera a pasta de trabalho Excel (.xlsx) profissional padronizada no template oficial:
      1. Quadro-Resumo (Dashboard executivo consolidado sem verbosidade)
      2. Tempo de Contribuição (Classificação por código, fórmula matricial dinâmica e expansão manual)
      3. RMI (Consolidação de salários corrigidos com teto e média 100%)
      4. Parâmetros (Banco de dados de tipos de recolhimento codificados e histórico)
    """
    wb = openpyxl.Workbook()
    wb.remove(wb.active)

    NAVY_HEADER = "1B365D"
    STEEL_BLUE = "2C5282"
    LIGHT_BLUE_FILL = "EBF8FF"
    ZEBRA_FILL = "F7FAFC"
    BORDER_COLOR = "CBD5E0"
    ACCENT_GREEN = "22543D"
    LIGHT_GREEN_FILL = "C6F6D5"
    ACCENT_GOLD = "744210"
    LIGHT_GOLD_FILL = "FEFCBF"
    GRAY_TEXT = "4A5568"

    thin_side = Side(border_style="thin", color=BORDER_COLOR)
    med_side = Side(border_style="medium", color=NAVY_HEADER)
    double_side = Side(border_style="double", color=NAVY_HEADER)

    cell_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)
    header_border = Border(left=thin_side, right=thin_side, top=med_side, bottom=med_side)
    total_border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=double_side)

    font_title = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    font_subtitle = Font(name="Calibri", size=10, italic=True, color="E2E8F0")
    font_sec_header = Font(name="Calibri", size=11, bold=True, color="FFFFFF")
    font_tbl_header = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    font_bold = Font(name="Calibri", size=10, bold=True, color="000000")
    font_regular = Font(name="Calibri", size=10, color="000000")
    font_small = Font(name="Calibri", size=9, color=GRAY_TEXT)
    font_kpi_num = Font(name="Calibri", size=13, bold=True, color=NAVY_HEADER)
    font_kpi_lbl = Font(name="Calibri", size=9, bold=True, color=GRAY_TEXT)

    fill_navy = PatternFill(start_color=NAVY_HEADER, end_color=NAVY_HEADER, fill_type="solid")
    fill_steel = PatternFill(start_color=STEEL_BLUE, end_color=STEEL_BLUE, fill_type="solid")
    fill_zebra = PatternFill(start_color=ZEBRA_FILL, end_color=ZEBRA_FILL, fill_type="solid")
    fill_light_blue = PatternFill(start_color=LIGHT_BLUE_FILL, end_color=LIGHT_BLUE_FILL, fill_type="solid")
    fill_kpi_green = PatternFill(start_color=LIGHT_GREEN_FILL, end_color=LIGHT_GREEN_FILL, fill_type="solid")
    fill_kpi_gold = PatternFill(start_color=LIGHT_GOLD_FILL, end_color=LIGHT_GOLD_FILL, fill_type="solid")

    align_center = Alignment(horizontal="center", vertical="center")
    align_left = Alignment(horizontal="left", vertical="center")
    align_right = Alignment(horizontal="right", vertical="center")
    align_header = Alignment(horizontal="center", vertical="center", wrap_text=True)

    # ==========================================================================
    # ABA 4: Parâmetros (Criada primeiro)
    # ==========================================================================
    ws_param = wb.create_sheet(title="Parâmetros")
    ws_param.views.sheetView[0].showGridLines = True

    ws_param.merge_cells("A1:I1")
    ws_param["A1"] = "BANCO DE DADOS E TABELA DE PARÂMETROS PREVIDENCIÁRIOS (RGPS)"
    ws_param["A1"].font = font_title
    ws_param["A1"].fill = fill_navy
    ws_param["A1"].alignment = align_center
    ws_param.row_dimensions[1].height = 26

    param_headers = ["Cód.", "Tipo de Recolhimento", "Categoria Legal", "Responsabilidade Tributária", "Alíquota Padrão", "Presunção CNIS", "Gera Carência?", "Válido p/ Tempo Comum?", "Efeito de Ausência no CNIS"]
    ws_param.row_dimensions[3].height = 24
    for c_idx, h_text in enumerate(param_headers, start=1):
        c = ws_param.cell(row=3, column=c_idx, value=h_text)
        c.font = font_tbl_header
        c.fill = fill_steel
        c.alignment = align_header
        c.border = header_border

    for idx, r_data in enumerate(TABELA_PARAMETROS_CODIGOS, start=4):
        ws_param.row_dimensions[idx].height = 20
        is_zebra = (idx % 2 == 0)
        for c_idx, val in enumerate(r_data, start=1):
            c = ws_param.cell(row=idx, column=c_idx, value=val)
            c.font = font_regular
            c.border = cell_border
            if is_zebra:
                c.fill = fill_zebra
            if c_idx == 1:
                c.alignment = align_center
                c.font = font_bold
            elif c_idx in [3, 4, 5, 6, 7, 8]:
                c.alignment = align_center
            else:
                c.alignment = align_left

    ws_param.column_dimensions["A"].width = 8
    ws_param.column_dimensions["B"].width = 38
    ws_param.column_dimensions["C"].width = 20
    ws_param.column_dimensions["D"].width = 28
    ws_param.column_dimensions["E"].width = 22
    ws_param.column_dimensions["F"].width = 16
    ws_param.column_dimensions["G"].width = 16
    ws_param.column_dimensions["H"].width = 24
    ws_param.column_dimensions["I"].width = 64.43

    # ==========================================================================
    # ABA 2: Tempo de Contribuição (Com matriz dinâmica e expansão manual)
    # ==========================================================================
    ws_tc = wb.create_sheet(title="Tempo de Contribuição")
    ws_tc.views.sheetView[0].showGridLines = False

    ws_tc.merge_cells("A1:O1")
    ws_tc["A1"] = "LEVANTAMENTO DETALHADO DE VÍNCULOS E APURAÇÃO DE TEMPO DE CONTRIBUIÇÃO"
    ws_tc["A1"].font = font_title
    ws_tc["A1"].fill = fill_navy
    ws_tc["A1"].alignment = align_center
    ws_tc.row_dimensions[1].height = 28

    ws_tc.merge_cells("A2:O2")
    ws_tc["A2"] = '="Segurado: "&\'Quadro-Resumo\'!B5&" | CPF: " &\'Quadro-Resumo\'!B6&" | NIT: "&\'Quadro-Resumo\'!F5'
    ws_tc["A2"].font = font_subtitle
    ws_tc["A2"].fill = fill_steel
    ws_tc["A2"].alignment = align_center
    ws_tc.row_dimensions[2].height = 18

    tc_headers = [
        "Seq.", "Empregador / Vínculo", "CNPJ / Inscrição", "Cód.",
        "Data Início", "Data Fim", "Mês Cheio", "Status",
        "Dias Brutos", "Concomit.", "Fator", "Dias Líquidos", "A-M-D Formatado",
        "Carência?", "Observações Legais"
    ]

    ws_tc.row_dimensions[4].height = 26
    for c_idx, h_text in enumerate(tc_headers, start=1):
        c = ws_tc.cell(row=4, column=c_idx, value=h_text)
        c.font = font_tbl_header
        c.fill = fill_navy
        c.alignment = align_header
        c.border = header_border
    # Colunas auxiliares ocultas: intervalo de dias que cada linha ocupa (mês inteiro em mês cheio),
    # base da Concomit. das linhas seguintes.
    ws_tc.cell(row=4, column=16, value="Cobertura Início")
    ws_tc.cell(row=4, column=17, value="Cobertura Fim")
    # R: a linha cobre todos os meses do seu intervalo (dias corridos, pré-Reforma ou salário-
    # maternidade); senão, só as competências aptas (as descartadas não geram tempo nem cobrem).
    # S: "Sim" no salário-maternidade, que conta após a Reforma sem remuneração (art. 19-C).
    ws_tc.cell(row=4, column=18, value="Cobre Sempre")
    ws_tc.cell(row=4, column=19, value="Sem Remuneração (B80)")
    for col in ("P", "Q", "R", "S"):
        ws_tc.column_dimensions[col].hidden = True

    rmi_c, rmi_f, rmi_g = "RMI!$C$11:$C$637", "RMI!$F$11:$F$637", "RMI!$G$11:$G$637"

    def formulas_tc(r: int) -> Dict[int, str]:
        """Fórmulas vivas de uma linha da aba (colunas G, I, J, L, M, P, Q). Mesma lógica de
        calcular_vinculos; vale para linhas do CNIS e linhas manuais."""
        vazio = f'OR(E{r}="",F{r}="")'
        pos = f'E{r}>DATE(2019,11,12)'
        mes_cheio = f'=IF({vazio},"",IF(OR({pos},D{r}="05",D{r}="06",D{r}="07",D{r}="08",D{r}="09",D{r}="10"),"Sim","Não"))'
        cob_ini = f'=IF({vazio},"",IF(G{r}="Sim",DATE(YEAR(E{r}),MONTH(E{r}),1),E{r}))'
        cob_fim = f'=IF({vazio},"",IF(G{r}="Sim",DATE(YEAR(F{r}),MONTH(F{r})+1,0),F{r}))'
        # Após a Reforma, só competências da aba RMI com remuneração consolidada >= salário mínimo.
        bruto = (
            f'=IF({vazio},"",IF(G{r}="Sim",IF(AND({pos},S{r}<>"Sim"),'
            f'30*SUMPRODUCT((YEAR({rmi_c})*12+MONTH({rmi_c})>=YEAR(E{r})*12+MONTH(E{r}))*'
            f'(YEAR({rmi_c})*12+MONTH({rmi_c})<=YEAR(F{r})*12+MONTH(F{r}))*({rmi_f}>={rmi_g})),'
            f'((YEAR(F{r})-YEAR(E{r}))*12+MONTH(F{r})-MONTH(E{r})+1)*30),'
            f'F{r}-E{r}+1))'
        )
        if r == 5:
            concomit = f'=IF({vazio},"",0)'
        else:
            def apta_global(dias: str) -> str:
                """Competência do dia com remuneração consolidada (todos os vínculos) >= S.M."""
                c = f'DATE(YEAR({dias}),MONTH({dias}),1)'
                return (f'(COUNTIFS({rmi_c},{c})>0)*'
                        f'(SUMIFS({rmi_f},{rmi_c},{c})>=SUMIFS({rmi_g},{rmi_c},{c}))')

            def coberto(dias: str) -> str:
                # Linha anterior que cobre sempre (R=1), ou qualquer linha anterior se a competência
                # do dia é apta: mês descartado de linha pós-Reforma não cobre (igual a calcular_vinculos).
                return (f'((COUNTIFS(P$5:P{r-1},"<="&{dias},Q$5:Q{r-1},">="&{dias},R$5:R{r-1},1)'
                        f'+{apta_global(dias)}*COUNTIFS(P$5:P{r-1},"<="&{dias},Q$5:Q{r-1},">="&{dias}))>0)')
            dias_linha = f'ROW(INDIRECT(E{r}&":"&F{r}))'
            dias_meses = f'ROW(INDIRECT(P{r}&":"&Q{r}))'
            peso_dia = f'30/DAY(DATE(YEAR({dias_meses}),MONTH({dias_meses})+1,0))'
            apta = (f'((E{r}<=DATE(2019,11,12))+({pos})*((S{r}="Sim")+(S{r}<>"Sim")*{apta_global(dias_meses)}))')
            # Dias corridos: dias já cobertos por linhas anteriores. Mês cheio: fração de cada
            # competência computada já coberta, a 30/dias-do-mês por dia (máximo de 30 por competência).
            concomit = (f'=IF({vazio},"",IF(G{r}="Sim",'
                        f'SUMPRODUCT({coberto(dias_meses)}*{peso_dia}*{apta}),'
                        f'SUMPRODUCT(--{coberto(dias_linha)})))')
        return {
            7: mes_cheio,
            9: bruto,
            10: concomit,
            12: f'=IF({vazio},"",ROUND((I{r}-J{r})*K{r},0))',
            13: f'=IF(OR(E{r}="",F{r}=""),"",TEXT(INT(L{r}/365),"00")&"-"&TEXT(INT(MOD(L{r},365)/30),"00")&"-"&TEXT(MOD(MOD(L{r},365),30),"00"))',
            16: cob_ini,
            17: cob_fim,
            18: f'=IF({vazio},"",IF(OR(G{r}="Não",E{r}<=DATE(2019,11,12),S{r}="Sim"),1,0))',
        }

    # Uma linha por segmento (quebras na Reforma e nos períodos de fator de especialidade),
    # a partir da data de início original; a sobreposição é descontada ao vivo em Concomit.
    linhas_vinc_expandidas = []
    for v in vinculos_calc:
        segs = v.get("segmentos") or []
        if not segs:
            linhas_vinc_expandidas.append({
                "origem": v["origem"], "empregador": v["empregador"],
                "cnpj": v["cnpj"], "cod_rec": v["cod_recolhimento"],
                "inicio": parse_date_br(v["inicio"]), "fim": None,
                "status": v["status"], "obs": v["observacoes"], "fator": 1,
            })
            continue
        multi = len(segs) > 1
        for seg in segs:
            suffix = ""
            if multi:
                suffix = " (Pré-EC 103)" if seg["tipo"] == "pre" else " (Pós-EC 103)"
            if seg["fator"] != 1:
                suffix += f" [Especial, fator {seg['fator']}]"
            elif seg.get("especial"):
                suffix += " [Especial, sem conversão]"
            linhas_vinc_expandidas.append({
                "origem": v["origem"], "empregador": f"{v['empregador']}{suffix}",
                "cnpj": v["cnpj"], "cod_rec": v["cod_recolhimento"],
                "inicio": parse_date_br(seg["inicio"]), "fim": parse_date_br(seg["fim"]),
                "status": v["status"], "obs": seg["observacoes"], "fator": seg["fator"],
                "sem_remun": bool(v.get("conta_sem_remuneracao")),
            })

    row_curr = 5

    for v_row in linhas_vinc_expandidas:
        ws_tc.row_dimensions[row_curr].height = 20
        is_zebra = (row_curr % 2 == 0)

        # Seq
        if row_curr == 5:
            ws_tc.cell(row=row_curr, column=1, value='=IF(B5="","",1)')
        else:
            ws_tc.cell(row=row_curr, column=1, value=f'=IF(B{row_curr}="","",A{row_curr-1}+1)')
        ws_tc.cell(row=row_curr, column=1).alignment = align_center

        # Empregador e CNPJ
        ws_tc.cell(row=row_curr, column=2, value=v_row["empregador"]).alignment = align_left
        ws_tc.cell(row=row_curr, column=3, value=v_row["cnpj"]).alignment = align_center

        # Cód. Recolhimento
        c_cod = ws_tc.cell(row=row_curr, column=4, value=v_row["cod_rec"])
        c_cod.alignment = align_center
        c_cod.font = font_bold

        # Início e Fim
        c_ini = ws_tc.cell(row=row_curr, column=5, value=v_row["inicio"])
        c_ini.number_format = "DD/MM/YYYY"
        c_ini.alignment = align_center

        c_fim = ws_tc.cell(row=row_curr, column=6, value=v_row["fim"])
        c_fim.number_format = "DD/MM/YYYY"
        c_fim.alignment = align_center

        # Status
        ws_tc.cell(row=row_curr, column=8, value=v_row["status"]).alignment = align_center

        # Fator (de especialidade) — valor de entrada (1 = sem conversão), aplicado sobre
        # (Dias Brutos - Concomit.).
        c_fator = ws_tc.cell(row=row_curr, column=11, value=v_row.get("fator", 1))
        c_fator.alignment = align_right
        c_fator.number_format = "0.0000"

        if v_row.get("sem_remun"):
            ws_tc.cell(row=row_curr, column=19, value="Sim")
        for col, formula in formulas_tc(row_curr).items():
            c = ws_tc.cell(row=row_curr, column=col, value=formula)
            c.alignment = align_center if col in (7, 13) else align_right
            if col in (9, 10, 12):
                c.number_format = "#,##0"
            elif col in (16, 17):
                c.number_format = "DD/MM/YYYY"

        ws_tc.cell(row=row_curr, column=14, value="Sim").alignment = align_center
        ws_tc.cell(row=row_curr, column=15, value=v_row["obs"]).alignment = align_left
        ws_tc.cell(row=row_curr, column=15).font = font_small

        for c in range(1, 16):
            ws_tc.cell(row=row_curr, column=c).border = cell_border
            if is_zebra:
                ws_tc.cell(row=row_curr, column=c).fill = fill_zebra

        row_curr += 1

    # 15 Linhas Reservadas de Expansão Manual
    EXPANSAO_LINHAS = 15
    start_manual_row = row_curr
    end_manual_row = row_curr + EXPANSAO_LINHAS - 1

    for r_m in range(start_manual_row, end_manual_row + 1):
        ws_tc.row_dimensions[r_m].height = 20
        is_zebra = (r_m % 2 == 0)

        # Seq
        ws_tc.cell(row=r_m, column=1, value=f'=IF(B{r_m}="","",A{r_m-1}+1)').alignment = align_center

        # Colunas de entrada manual vazias
        ws_tc.cell(row=r_m, column=2, value=None).alignment = align_left
        ws_tc.cell(row=r_m, column=3, value=None).alignment = align_center
        ws_tc.cell(row=r_m, column=4, value=None).alignment = align_center
        ws_tc.cell(row=r_m, column=5, value=None).alignment = align_center
        ws_tc.cell(row=r_m, column=6, value=None).alignment = align_center

        ws_tc.cell(row=r_m, column=8, value=None).alignment = align_center

        # Fator (padrão 1 = sem conversão; editável pelo operador)
        c_fator_m = ws_tc.cell(row=r_m, column=11, value=1)
        c_fator_m.alignment = align_right
        c_fator_m.number_format = "0.0000"

        # Mesmas fórmulas das linhas do CNIS: a linha manual entra na concomitância e nos subtotais.
        for col, formula in formulas_tc(r_m).items():
            c = ws_tc.cell(row=r_m, column=col, value=formula)
            c.alignment = align_center if col in (7, 13) else align_right
            if col in (9, 10, 12):
                c.number_format = "#,##0"
            elif col in (16, 17):
                c.number_format = "DD/MM/YYYY"

        ws_tc.cell(row=r_m, column=14, value=None).alignment = align_center
        ws_tc.cell(row=r_m, column=15, value=None).alignment = align_left

        for c in range(1, 16):
            ws_tc.cell(row=r_m, column=c).border = cell_border
            if is_zebra:
                ws_tc.cell(row=r_m, column=c).fill = fill_zebra

    # Totais e Subtotais
    row_tot_hdr = end_manual_row + 1
    row_tot = end_manual_row + 2
    row_sub_hdr = end_manual_row + 3
    row_sub_pre = end_manual_row + 4
    row_sub_pos = end_manual_row + 5

    # Cabeçalho Total
    ws_tc.row_dimensions[row_tot_hdr].height = 22
    for c in range(1, 16):
        ws_tc.cell(row=row_tot_hdr, column=c).fill = fill_steel
        ws_tc.cell(row=row_tot_hdr, column=c).font = font_tbl_header
        ws_tc.cell(row=row_tot_hdr, column=c).border = cell_border
    ws_tc.cell(row=row_tot_hdr, column=1, value="TOTAL").alignment = align_left
    ws_tc.cell(row=row_tot_hdr, column=12, value="Dias Líquidos").alignment = align_center
    ws_tc.cell(row=row_tot_hdr, column=13, value="A-M-D").alignment = align_center
    ws_tc.cell(row=row_tot_hdr, column=14, value="Meses").alignment = align_center

    # Linha de Valores do Total
    ws_tc.row_dimensions[row_tot].height = 24
    for c in range(1, 16):
        ws_tc.cell(row=row_tot, column=c).border = cell_border
    c_tot_l = ws_tc.cell(row=row_tot, column=12, value=f"=SUM(L5:L{end_manual_row})")
    c_tot_l.font = font_bold
    c_tot_l.alignment = align_right
    c_tot_l.number_format = "#,##0"

    c_tot_m = ws_tc.cell(row=row_tot, column=13, value=f'=IF(L{row_tot}="","",TEXT(INT(L{row_tot}/365),"00")&"-"&TEXT(INT(MOD(L{row_tot},365)/30),"00")&"-"&TEXT(MOD(MOD(L{row_tot},365),30),"00"))')
    c_tot_m.font = font_bold
    c_tot_m.alignment = align_center

    c_tot_n = ws_tc.cell(row=row_tot, column=14, value=f'=IF(L{row_tot}="","",ROUND(L{row_tot}/30,1))')
    c_tot_n.font = font_bold
    c_tot_n.alignment = align_right

    # Cabeçalho Subtotais
    ws_tc.row_dimensions[row_sub_hdr].height = 22
    for c in range(1, 16):
        ws_tc.cell(row=row_sub_hdr, column=c).fill = fill_steel
        ws_tc.cell(row=row_sub_hdr, column=c).font = font_tbl_header
        ws_tc.cell(row=row_sub_hdr, column=c).border = cell_border
    ws_tc.cell(row=row_sub_hdr, column=1, value="SUBTOTAIS POR MARCO TEMPORAL (EC 103/2019):").alignment = align_left
    ws_tc.cell(row=row_sub_hdr, column=13, value="A-M-D").alignment = align_center
    ws_tc.cell(row=row_sub_hdr, column=14, value="Meses").alignment = align_center
    ws_tc.cell(row=row_sub_hdr, column=15, value="Observações").alignment = align_left

    # Subtotal Pré-Reforma
    ws_tc.row_dimensions[row_sub_pre].height = 20
    ws_tc.merge_cells(start_row=row_sub_pre, start_column=1, end_row=row_sub_pre, end_column=11)
    ws_tc.cell(row=row_sub_pre, column=1, value="a) Tempo Apurado até a Reforma (até 12/11/2019 - Dias Corridos):").alignment = align_right
    ws_tc.cell(row=row_sub_pre, column=1).font = font_bold
    for c in range(1, 16):
        ws_tc.cell(row=row_sub_pre, column=c).border = cell_border

    # Classificação pela Data Fim: toda linha termina até 12/11/2019 (pré) ou depois (pós), pois os
    # vínculos são cortados na Reforma; a ordem das linhas não é cronológica.
    c_spre_l = ws_tc.cell(row=row_sub_pre, column=12, value=f'=SUMIFS(L5:L{end_manual_row},F5:F{end_manual_row},"<="&DATE(2019,11,12))')
    c_spre_l.alignment = align_right
    c_spre_l.font = font_bold
    c_spre_l.number_format = "#,##0"

    c_spre_m = ws_tc.cell(row=row_sub_pre, column=13, value=f'=IF(L{row_sub_pre}="","",TEXT(INT(L{row_sub_pre}/365),"00")&"-"&TEXT(INT(MOD(L{row_sub_pre},365)/30),"00")&"-"&TEXT(MOD(MOD(L{row_sub_pre},365),30),"00"))')
    c_spre_m.alignment = align_center

    c_spre_n = ws_tc.cell(row=row_sub_pre, column=14, value=f'=IF(L{row_sub_pre}="","",ROUND(L{row_sub_pre}/30,1))')
    c_spre_n.alignment = align_right

    ws_tc.cell(row=row_sub_pre, column=15, value="Base para pedágio e direito adquirido").font = font_small

    # Subtotal Pós-Reforma
    ws_tc.row_dimensions[row_sub_pos].height = 20
    ws_tc.merge_cells(start_row=row_sub_pos, start_column=1, end_row=row_sub_pos, end_column=11)
    ws_tc.cell(row=row_sub_pos, column=1, value="b) Tempo Apurado após a Reforma (a partir de 13/11/2019 - Mês Cheio 30d):").alignment = align_right
    ws_tc.cell(row=row_sub_pos, column=1).font = font_bold
    for c in range(1, 16):
        ws_tc.cell(row=row_sub_pos, column=c).border = cell_border

    c_spos_l = ws_tc.cell(row=row_sub_pos, column=12, value=f'=SUMIFS(L5:L{end_manual_row},F5:F{end_manual_row},">="&DATE(2019,11,13))')
    c_spos_l.alignment = align_right
    c_spos_l.font = font_bold
    c_spos_l.number_format = "#,##0"

    c_spos_m = ws_tc.cell(row=row_sub_pos, column=13, value=f'=IF(L{row_sub_pos}="","",TEXT(INT(L{row_sub_pos}/365),"00")&"-"&TEXT(INT(MOD(L{row_sub_pos},365)/30),"00")&"-"&TEXT(MOD(MOD(L{row_sub_pos},365),30),"00"))')
    c_spos_m.alignment = align_center

    c_spos_n = ws_tc.cell(row=row_sub_pos, column=14, value=f'=IF(L{row_sub_pos}="","",ROUND(L{row_sub_pos}/30,1))')
    c_spos_n.alignment = align_right

    ws_tc.cell(row=row_sub_pos, column=15, value="Mês cheio apurado a 30 dias").font = font_small

    ws_tc.column_dimensions["A"].width = 8.0
    ws_tc.column_dimensions["B"].width = 58.57
    ws_tc.column_dimensions["C"].width = 22.0
    ws_tc.column_dimensions["D"].width = 8.0
    ws_tc.column_dimensions["E"].width = 13.0
    ws_tc.column_dimensions["F"].width = 13.0
    ws_tc.column_dimensions["G"].width = 12.0
    ws_tc.column_dimensions["H"].width = 13.0
    ws_tc.column_dimensions["I"].width = 8.15
    ws_tc.column_dimensions["J"].width = 9.86
    ws_tc.column_dimensions["K"].width = 9.0
    ws_tc.column_dimensions["L"].width = 10.71
    ws_tc.column_dimensions["M"].width = 12.0
    ws_tc.column_dimensions["N"].width = 12.0
    ws_tc.column_dimensions["O"].width = 51.0

    # ==========================================================================
    # ABA 3: RMI (Consolidação Mensal com Teto RGPS e Tema 1070 STJ)
    # ==========================================================================
    ws_rmi = wb.create_sheet(title="RMI")
    ws_rmi.views.sheetView[0].showGridLines = False
    ws_rmi.freeze_panes = "A11"

    ws_rmi.merge_cells("A1:N1")
    ws_rmi["A1"] = "APURAÇÃO DO PERÍODO BÁSICO DE CÁLCULO (PBC) E RENDA MENSAL INICIAL (RMI)"
    ws_rmi["A1"].font = font_title
    ws_rmi["A1"].fill = fill_navy
    ws_rmi["A1"].alignment = align_center
    ws_rmi.row_dimensions[1].height = 28

    ws_rmi.merge_cells("A2:N2")
    ws_rmi["A2"] = '="Segurado: "&\'Quadro-Resumo\'!B5&" | "&\'Quadro-Resumo\'!G12'
    ws_rmi["A2"].font = font_subtitle
    ws_rmi["A2"].fill = fill_steel
    ws_rmi["A2"].alignment = align_center
    ws_rmi.row_dimensions[2].height = 18

    # Painel Resumo RMI
    max_rmi_rows_total = 637
    ws_rmi.row_dimensions[4].height = 20
    ws_rmi.row_dimensions[5].height = 20
    ws_rmi.row_dimensions[6].height = 20
    ws_rmi.row_dimensions[7].height = 20
    ws_rmi.row_dimensions[8].height = 22

    ws_rmi.cell(row=4, column=1, value="Competências no PBC (>= 07/1994):").font = font_bold
    c_d4 = ws_rmi.cell(row=4, column=4, value=f'=COUNTIF(M11:M{max_rmi_rows_total}, "Sim")')
    c_d4.font = font_bold
    c_d4.alignment = align_right

    ws_rmi.cell(row=5, column=1, value="Soma dos Salários Corrigidos:").font = font_bold
    c_d5 = ws_rmi.cell(row=5, column=4, value=f'=SUMIF(M11:M{max_rmi_rows_total}, "Sim", K11:K{max_rmi_rows_total})')
    c_d5.font = font_bold
    c_d5.alignment = align_right
    c_d5.number_format = '"R$ "#,##0.00'

    ws_rmi.cell(row=6, column=1, value="Média Aritmética Simples (100% PBC):").font = font_bold
    c_d6 = ws_rmi.cell(row=6, column=4, value='=D5/D4')
    c_d6.font = font_kpi_num
    c_d6.alignment = align_right
    c_d6.number_format = '"R$ "#,##0.00'

    ws_rmi.cell(row=7, column=1, value="Coeficiente Aplicável (Regra Geral):").font = font_bold
    c_d7 = ws_rmi.cell(row=7, column=4, value="='Quadro-Resumo'!F14")
    c_d7.font = font_bold
    c_d7.alignment = align_right
    c_d7.number_format = "0.0%"

    ws_rmi.cell(row=8, column=1, value="RMI com Fator:").font = font_bold
    c_d8 = ws_rmi.cell(row=8, column=4, value='=D6*D7')
    c_d8.font = font_kpi_num
    c_d8.alignment = align_right
    c_d8.number_format = '"R$ "#,##0.00'

    for r in range(4, 9):
        for c in range(1, 5):
            ws_rmi.cell(row=r, column=c).border = cell_border

    # Caixa Informativa de Parâmetros da RMI
    ws_rmi.merge_cells("J4:N8")
    ws_rmi["J4"] = (
        "PARÂMETROS NORMATIVOS DA RMI:\n"
        "• PBC (Marco 07/1994): Competências anteriores geram tempo comum na Aba 2, mas não integram o cálculo monetário.\n"
        "• Concomitância (Tema 1070 STJ): Remunerações simultâneas no mesmo mês são somadas integralmente até o Teto do RGPS.\n"
        "• Média 100%: Aplicação do Art. 26 da EC 103/2019 com fator de atualização oficial da Portaria MPS.\n"
        "• Expansão: Linhas reservadas no final da tabela para lançamento manual de competências extras."
    )
    ws_rmi["J4"].font = font_small
    ws_rmi["J4"].alignment = Alignment(horizontal="left", vertical="top", wrap_text=True)
    for r in range(4, 9):
        for c in range(10, 15):
            ws_rmi.cell(row=r, column=c).border = cell_border

    rmi_headers = [
        "Seq.", "Competência", "Data Comp.", "Empregador(es) / Vínculo",
        "Cód.", "Remuneração Original", "Salário Mínimo", "Teto RGPS",
        "Salário Base PBC", "Fator MPS", "Salário Corrigido (R$)", "Relação S.M.",
        "Conta RMI?", "Observações Legais"
    ]

    ws_rmi.row_dimensions[10].height = 26
    for c_idx, h_text in enumerate(rmi_headers, start=1):
        c = ws_rmi.cell(row=10, column=c_idx, value=h_text)
        c.font = font_tbl_header
        c.fill = fill_navy
        c.alignment = align_header
        c.border = header_border

    r_rmi = 11
    for it in valores_calc:
        ws_rmi.row_dimensions[r_rmi].height = 19
        is_zebra = (r_rmi % 2 == 0)

        ws_rmi.cell(row=r_rmi, column=1, value=it["seq"]).alignment = align_center
        ws_rmi.cell(row=r_rmi, column=2, value=it["competencia"]).alignment = align_center

        c_d = ws_rmi.cell(row=r_rmi, column=3, value=it["data_comp"])
        c_d.number_format = "MM/YYYY"
        c_d.alignment = align_center

        ws_rmi.cell(row=r_rmi, column=4, value=it["empregador"]).alignment = align_left
        ws_rmi.cell(row=r_rmi, column=5, value=it["cod_recolhimento"]).alignment = align_center

        c_rem = ws_rmi.cell(row=r_rmi, column=6, value=it["remuneracao_float"])
        c_rem.alignment = align_right
        if it["data_comp"] >= date(1994, 7, 1):
            c_rem.number_format = '"R$ "#,##0.00'
        elif "CR$" in it["remuneracao_orig_str"]:
            c_rem.number_format = '"CR$ "#,##0.00'
        else:
            c_rem.number_format = '"Cr$ "#,##0.00'

        c_sm = ws_rmi.cell(row=r_rmi, column=7, value=it["salario_minimo_float"])
        c_sm.alignment = align_right
        if it["data_comp"] >= date(1994, 7, 1):
            c_sm.number_format = '"R$ "#,##0.00'
        elif "CR$" in it["salario_minimo_str"]:
            c_sm.number_format = '"CR$ "#,##0.00'
        else:
            c_sm.number_format = '"Cr$ "#,##0.00'

        c_teto = ws_rmi.cell(row=r_rmi, column=8, value=it["teto_rgps_float"] if it["teto_rgps_float"] > 0 else None)
        c_teto.alignment = align_right
        if it["teto_rgps_float"] > 0:
            c_teto.number_format = '"R$ "#,##0.00'

        # Salário Base PBC (limitado ao teto se houver)
        if it["data_comp"] >= date(1994, 7, 1):
            c_base = ws_rmi.cell(row=r_rmi, column=9, value=f"=IF(H{r_rmi}>0, MIN(F{r_rmi}, H{r_rmi}), F{r_rmi})")
            c_base.number_format = '"R$ "#,##0.00'
        else:
            c_base = ws_rmi.cell(row=r_rmi, column=9, value=0)
            c_base.number_format = '"R$ "-'
        c_base.alignment = align_right

        # Fator MPS
        c_fat = ws_rmi.cell(row=r_rmi, column=10, value=it["fator_correcao_float"] if it["fator_correcao_float"] else "N/A")
        c_fat.alignment = align_right
        if it["fator_correcao_float"]:
            c_fat.number_format = "0.000000"

        # Salário Corrigido
        if it["data_comp"] >= date(1994, 7, 1):
            c_corr = ws_rmi.cell(row=r_rmi, column=11, value=f"=I{r_rmi}*J{r_rmi}")
            c_corr.number_format = '"R$ "#,##0.00'
        else:
            c_corr = ws_rmi.cell(row=r_rmi, column=11, value=0)
            c_corr.number_format = '"R$ "-'
        c_corr.alignment = align_right

        # Relação SM
        c_rel = ws_rmi.cell(row=r_rmi, column=12, value=f"=IF(G{r_rmi}>0, F{r_rmi}/G{r_rmi}, 0)")
        c_rel.alignment = align_right
        c_rel.number_format = '0.00"x"'

        c_cnt = ws_rmi.cell(row=r_rmi, column=13, value=it["conta_rmi"])
        c_cnt.alignment = align_center

        c_obs = ws_rmi.cell(row=r_rmi, column=14, value=it["observacoes"])
        c_obs.alignment = align_left
        c_obs.font = font_small

        for c in range(1, 15):
            ws_rmi.cell(row=r_rmi, column=c).border = cell_border
            if is_zebra:
                ws_rmi.cell(row=r_rmi, column=c).fill = fill_zebra

        r_rmi += 1

    last_val_row = r_rmi - 1

    # Formatação de bordas para linhas reservadas até max_rmi_rows_total
    for r_extra in range(r_rmi, max_rmi_rows_total + 1):
        for c in range(1, 15):
            ws_rmi.cell(row=r_extra, column=c).border = cell_border

    ws_rmi.column_dimensions["A"].width = 8.0
    ws_rmi.column_dimensions["B"].width = 14.0
    ws_rmi.column_dimensions["C"].width = 13.0
    ws_rmi.column_dimensions["D"].width = 44.0
    ws_rmi.column_dimensions["E"].width = 8.0
    ws_rmi.column_dimensions["F"].width = 22.0
    ws_rmi.column_dimensions["G"].width = 20.0
    ws_rmi.column_dimensions["H"].width = 13.0
    ws_rmi.column_dimensions["I"].width = 13.0
    ws_rmi.column_dimensions["J"].width = 14.0
    ws_rmi.column_dimensions["K"].width = 22.0
    ws_rmi.column_dimensions["L"].width = 14.0
    ws_rmi.column_dimensions["M"].width = 13.0
    ws_rmi.column_dimensions["N"].width = 45.0

    # ==========================================================================
    # ABA 1: Quadro-Resumo (Dashboard Executivo Consolidado)
    # ==========================================================================
    ws_resumo = wb.create_sheet(title="Quadro-Resumo")
    ws_resumo.views.sheetView[0].showGridLines = False
    ws_resumo.freeze_panes = "A3"

    ws_resumo.merge_cells("A1:H1")
    ws_resumo["A1"] = "SISTEMA DE CÁLCULO PREVIDENCIÁRIO — RGPS"
    ws_resumo["A1"].font = font_title
    ws_resumo["A1"].fill = fill_navy
    ws_resumo["A1"].alignment = align_center
    ws_resumo.row_dimensions[1].height = 28

    ws_resumo.merge_cells("A2:H2")
    ws_resumo["A2"] = "Quadro-Resumo Executivo do Segurado e Resultados Consolidados"
    ws_resumo["A2"].font = font_subtitle
    ws_resumo["A2"].fill = fill_steel
    ws_resumo["A2"].alignment = align_center
    ws_resumo.row_dimensions[2].height = 18

    # Bloco Identificação
    ws_resumo.merge_cells("A4:H4")
    ws_resumo["A4"] = "1. IDENTIFICAÇÃO DO SEGURADO"
    ws_resumo["A4"].font = font_sec_header
    ws_resumo["A4"].fill = fill_steel
    ws_resumo["A4"].alignment = align_left
    ws_resumo.row_dimensions[4].height = 20

    dt_nasc_obj = parse_date_br(filiado.get("data_nascimento", ""))
    der_dt_obj = parse_date_br(der_str) if der_str else (parse_date_br(vinculos_calc[-1]["fim"]) if vinculos_calc else date.today())

    dados_segurado = [
        ("Nome Completo:", filiado.get("nome", "-"), "NIT / PIS:", filiado.get("nit", "-")),
        ("CPF:", filiado.get("cpf", "-"), "Data de Nascimento:", dt_nasc_obj or filiado.get("data_nascimento", "-")),
        ("Nome da Mãe:", filiado.get("nome_mae", "-"), "DER / Data-Base:", der_dt_obj),
        ("Espécie Solicitada:", "Aposentadoria por Tempo de Contribuição / Transição EC 103", "Idade na DER:", '=DATEDIF(F6, F7, "y") & " anos, " & DATEDIF(F6, F7, "ym") & " meses e " & DATEDIF(F6, F7, "md") & " dias"')
    ]

    for idx, (l1, v1, l2, v2) in enumerate(dados_segurado, start=5):
        ws_resumo.row_dimensions[idx].height = 20
        ws_resumo.cell(row=idx, column=1, value=l1).font = font_bold
        ws_resumo.cell(row=idx, column=1).alignment = align_left
        ws_resumo.cell(row=idx, column=1).border = cell_border
        
        ws_resumo.merge_cells(start_row=idx, start_column=2, end_row=idx, end_column=4)
        c_val1 = ws_resumo.cell(row=idx, column=2, value=v1)
        c_val1.font = font_regular
        c_val1.alignment = align_left
        for c in range(2, 5):
            ws_resumo.cell(row=idx, column=c).border = cell_border
            
        ws_resumo.cell(row=idx, column=5, value=l2).font = font_bold
        ws_resumo.cell(row=idx, column=5).alignment = align_left
        ws_resumo.cell(row=idx, column=5).border = cell_border
        
        ws_resumo.merge_cells(start_row=idx, start_column=6, end_row=idx, end_column=8)
        c_val2 = ws_resumo.cell(row=idx, column=6, value=v2)
        c_val2.font = font_regular
        c_val2.alignment = align_left
        if isinstance(v2, (datetime, date)):
            c_val2.number_format = "DD/MM/YYYY"
        for c in range(6, 9):
            ws_resumo.cell(row=idx, column=c).border = cell_border

    # Bloco Síntese Tempo e RMI
    ws_resumo.merge_cells("A10:D10")
    ws_resumo["A10"] = "2. SÍNTESE DO TEMPO DE CONTRIBUIÇÃO"
    ws_resumo["A10"].font = font_sec_header
    ws_resumo["A10"].fill = fill_steel
    ws_resumo["A10"].alignment = align_left

    ws_resumo.merge_cells("E10:H10")
    ws_resumo["E10"] = "3. SÍNTESE DA RENDA MENSAL INICIAL (PBC)"
    ws_resumo["E10"].font = font_sec_header
    ws_resumo["E10"].fill = fill_steel
    ws_resumo["E10"].alignment = align_left

    ref_mps = tabela_mps.get("referencia_portaria", "Portaria MPS")
    # Carência = competências distintas apuradas pelo script (não acompanha linhas manuais nem
    # dias convertidos por fator de especialidade).
    kpi_tempo = [
        ("Tempo Líquido Total:", f"='Tempo de Contribuição'!L{row_tot}", f"='Tempo de Contribuição'!M{row_tot}"),
        ("Até a Reforma (12/11/19):", f"='Tempo de Contribuição'!L{row_sub_pre}", f"='Tempo de Contribuição'!M{row_sub_pre}"),
        ("Após a Reforma (13/11/19):", f"='Tempo de Contribuição'!L{row_sub_pos}", f"='Tempo de Contribuição'!M{row_sub_pos}"),
        ("Carência (competências):", apurar_carencia(vinculos_calc), '=IF(B14<180,"Carência NÃO atingida (>= 180)","Carência atingida (>= 180)") & " — linhas manuais não incluídas"')
    ]

    kpi_rmi = [
        ("Competências no PBC (>= 07/1994):", "=RMI!D4", "Apuradas c/ atualização oficial"),
        ("Soma dos Salários Corrigidos:", "=RMI!D5", ref_mps if ref_mps.startswith("Mês de Referência:") else f"Mês de Referência: {ref_mps}"),
        ("Média Simples (100% do PBC):", "=RMI!D6", "Art. 26 da EC 103/2019"),
        ("Coeficiente Legal (Regra Geral):", f"=0.6+MAX(0,(TRUNC(B11/365)-{15 if sexo == 'F' else 20})*0.02)",
         "60% + 2% ao ano > 15a TC (mulher — art. 26, § 5º)" if sexo == "F" else
         ("60% + 2% ao ano > 20a TC" + ("" if sexo == "M" else " (homem; mulher: > 15a — informe --sexo)")))
    ]

    for idx in range(4):
        r = 11 + idx
        ws_resumo.row_dimensions[r].height = 24
        # Tempo
        t_lbl, t_val, t_sub = kpi_tempo[idx]
        ws_resumo.cell(row=r, column=1, value=t_lbl).font = font_bold
        ws_resumo.cell(row=r, column=1).alignment = align_left
        ws_resumo.cell(row=r, column=1).border = cell_border
        
        c_t_val = ws_resumo.cell(row=r, column=2, value=t_val)
        c_t_val.font = font_bold
        c_t_val.alignment = align_right
        c_t_val.border = cell_border
        
        ws_resumo.merge_cells(start_row=r, start_column=3, end_row=r, end_column=4)
        c_sub_t = ws_resumo.cell(row=r, column=3, value=t_sub)
        c_sub_t.font = font_regular
        c_sub_t.alignment = align_center
        for c in range(3, 5):
            ws_resumo.cell(row=r, column=c).border = cell_border

        # RMI
        r_lbl, r_val, r_sub = kpi_rmi[idx]
        ws_resumo.cell(row=r, column=5, value=r_lbl).font = font_bold
        ws_resumo.cell(row=r, column=5).alignment = align_left
        ws_resumo.cell(row=r, column=5).border = cell_border
        
        c_r_val = ws_resumo.cell(row=r, column=6, value=r_val)
        c_r_val.font = font_bold
        c_r_val.alignment = align_right
        c_r_val.border = cell_border
        if idx in [1, 2]:
            c_r_val.number_format = '"R$ "#,##0.00'
        elif idx == 3:
            c_r_val.number_format = '0.0%'

        ws_resumo.merge_cells(start_row=r, start_column=7, end_row=r, end_column=8)
        c_sub_r = ws_resumo.cell(row=r, column=7, value=r_sub)
        c_sub_r.font = font_regular
        c_sub_r.alignment = align_center
        for c in range(7, 9):
            ws_resumo.cell(row=r, column=c).border = cell_border

    # Card RMI Estimada — só faz sentido mostrar a fórmula única da "regra geral" quando
    # nenhuma regra de transição está sendo analisada; com --ec103-transicao, a RMI varia
    # por regra (ver seção 5, cada regra tem sua própria RMI estimada e coeficiente correto).
    usar_regra_transicao = bool(ec103_transicao and sexo and dt_nasc_obj)
    ws_resumo.row_dimensions[15].height = 28
    ws_resumo.merge_cells("E15:F15")
    ws_resumo["E15"] = "RMI Estimada (Média x Coeficiente):"
    ws_resumo["E15"].font = font_kpi_lbl
    ws_resumo["E15"].alignment = align_right
    for c in range(5, 7):
        ws_resumo.cell(row=15, column=c).border = cell_border

    ws_resumo.merge_cells("G15:H15")
    if usar_regra_transicao:
        ws_resumo["G15"] = "Ver seção 5 (varia por regra de transição aplicável)"
        ws_resumo["G15"].font = font_regular
    else:
        ws_resumo["G15"] = "=F13*F14"
        ws_resumo["G15"].font = font_kpi_num
        ws_resumo["G15"].number_format = '"R$ "#,##0.00'
    ws_resumo["G15"].fill = fill_kpi_green
    ws_resumo["G15"].alignment = align_center
    for c in range(7, 9):
        ws_resumo.cell(row=15, column=c).border = cell_border

    # Tempo especial efetivo (sem conversão) e data em que o tempo exigido foi/será atingido.
    tempo_especial = apurar_tempo_especial(vinculos_calc)
    if tempo_especial:
        te = tempo_especial
        if te["data_atingida"] is None:
            te_sub = f"{te['atividade_anos']}a não atingidos; sem exposição em curso"
        elif te["projetada"]:
            te_sub = f"{te['atividade_anos']}a previstos p/ ≈ {format_date_br(te['data_atingida'])}"
        else:
            te_sub = f"{te['atividade_anos']}a atingidos em ≈ {format_date_br(te['data_atingida'])}"
        ws_resumo.cell(row=15, column=1, value="Tempo Especial (s/ conversão):").font = font_bold
        ws_resumo.cell(row=15, column=1).alignment = align_left
        c_te = ws_resumo.cell(row=15, column=2, value=te["dias_total"])
        c_te.font = font_bold
        c_te.alignment = align_right
        ws_resumo.merge_cells(start_row=15, start_column=3, end_row=15, end_column=4)
        c_te_sub = ws_resumo.cell(row=15, column=3, value=f"{dias_para_amd(te['dias_total'])} — {te_sub}")
        c_te_sub.font = font_regular
        c_te_sub.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for c in range(1, 5):
            ws_resumo.cell(row=15, column=c).border = cell_border

    # Bloco Diagnóstico Executivo
    ws_resumo.merge_cells("A17:H17")
    ws_resumo["A17"] = "4. DIAGNÓSTICO EXECUTIVO DO CASO"
    ws_resumo["A17"].font = font_sec_header
    ws_resumo["A17"].fill = fill_steel
    ws_resumo["A17"].alignment = align_left

    diagnosticos = [
        ("Enquadramento:", "Vínculos apurados a partir do extrato CNIS oficial com cruzamento de presunção legal e alíquotas."),
        ("Concomitância:", "Tratamento de sobreposições de vínculos no tempo (dias únicos) e soma das remunerações no PBC (Tema 1070 STJ)."),
        ("Reforma da Previdência:", "Corte determinístico em 12/11/2019 (dias corridos) e 13/11/2019 (mês cheio de 30 dias para competências >= Salário Mínimo)."),
        ("Expansão Cadastral:", "Aba 'Tempo de Contribuição' preparada para recepção de vínculos manuais (CTPS, rural ou certidão CTC).")
    ]

    for idx, (dtit, dtxt) in enumerate(diagnosticos, start=18):
        ws_resumo.row_dimensions[idx].height = 22
        ws_resumo.cell(row=idx, column=1, value=dtit).font = font_bold
        ws_resumo.cell(row=idx, column=1).alignment = align_left
        ws_resumo.cell(row=idx, column=1).border = cell_border
        
        ws_resumo.merge_cells(start_row=idx, start_column=2, end_row=idx, end_column=8)
        c_d = ws_resumo.cell(row=idx, column=2, value=dtxt)
        c_d.font = font_regular
        c_d.alignment = align_left
        for c in range(2, 9):
            ws_resumo.cell(row=idx, column=c).border = cell_border

    # Bloco Regras de Transição EC 103/2019 (opcional, via --ec103-transicao)
    if usar_regra_transicao:
        _rmi_aptas = [it for it in valores_calc if it["conta_rmi"] == "Sim" and it["valor_atualizado_float"] is not None]
        media_pbc_float = (sum(it["valor_atualizado_float"] for it in _rmi_aptas) / len(_rmi_aptas)) if _rmi_aptas else None

        dias_simpl, dias_simpl_pre = apurar_plano_simplificado(vinculos_calc)
        transicoes = analisar_transicoes_ec103(sexo, dt_nasc_obj, der_dt_obj, total_dias_pre + total_dias_pos, total_dias_pre,
                                                 expectativa_sobrevida, media_pbc=media_pbc_float,
                                                 dias_plano_simplificado=dias_simpl,
                                                 dias_plano_simplificado_pre=dias_simpl_pre,
                                                 filiado_antes_reforma=filiado_antes_da_reforma(vinculos_calc))
        if tempo_especial:
            transicoes.insert(0, analisar_aposentadoria_especial(sexo, der_dt_obj, tempo_especial, apurar_carencia(vinculos_calc),
                                                                 total_dias_pre + total_dias_pos, media_pbc=media_pbc_float))

        ws_resumo.merge_cells("A23:H23")
        ws_resumo["A23"] = ("5. APOSENTADORIA ESPECIAL, REGRAS DE TRANSIÇÃO E REGRA PERMANENTE (EC 103/2019) — ANÁLISE COMPARATIVA (SEM ELEIÇÃO AUTOMÁTICA DE \"MELHOR REGRA\")"
                            if tempo_especial else
                            "5. REGRAS DE TRANSIÇÃO E REGRA PERMANENTE (EC 103/2019) — ANÁLISE COMPARATIVA (SEM ELEIÇÃO AUTOMÁTICA DE \"MELHOR REGRA\")")
        ws_resumo["A23"].font = font_sec_header
        ws_resumo["A23"].fill = fill_steel
        ws_resumo["A23"].alignment = align_left

        align_wrap = Alignment(horizontal="left", vertical="top", wrap_text=True)
        row_t = 24
        for regra in transicoes:
            ws_resumo.row_dimensions[row_t].height = 78
            elegivel_regra = bool(regra.get("ja_cumprido"))

            ws_resumo.merge_cells(start_row=row_t, start_column=1, end_row=row_t, end_column=2)
            nome_txt = regra['regra'] if regra['implementado'] else f"{regra['regra']}\n\n⚠ RMI pendente"
            c_nome = ws_resumo.cell(row=row_t, column=1, value=nome_txt)
            c_nome.font = font_bold
            c_nome.alignment = align_wrap

            ws_resumo.merge_cells(start_row=row_t, start_column=3, end_row=row_t, end_column=5)
            data_cump = regra.get("data_cumprimento")
            if regra.get("data_cumprimento_txt"):
                data_cump_txt = regra["data_cumprimento_txt"]
            elif data_cump is None:
                data_cump_txt = "Não aplicável ao caso."
            elif regra.get("ja_cumprido"):
                data_cump_txt = f"Requisitos já cumpridos na DER ({format_date_br(der_dt_obj)})."
            else:
                data_cump_txt = f"Projeção (contribuição ordinária continuada, mês cheio): {format_date_br(data_cump)}."
            c_req = ws_resumo.cell(row=row_t, column=3, value=f"Requisitos: {regra['requisitos']}\nSituação: {regra['situacao']}\nDetalhe: {regra['detalhe']}\nData de cumprimento: {data_cump_txt}")
            c_req.font = font_regular
            c_req.alignment = align_wrap

            ws_resumo.merge_cells(start_row=row_t, start_column=6, end_row=row_t, end_column=8)
            obs_txt = f"\nObs.: {regra['observacao']}" if regra["observacao"] else ""
            rmi_est = regra.get("rmi_estimada")
            if rmi_est is not None:
                rmi_txt = f"\nRMI estimada desta regra (na DER): R$ {format_currency_br(rmi_est)}"
            elif regra.get("data_cumprimento") is None:
                rmi_txt = ""  # regra não aplicável ao caso — já dito em "Coeficiente/RMI" acima, sem repetir
            else:
                rmi_txt = "\nRMI estimada desta regra: indisponível (sem competências no PBC ou fator previdenciário pendente)."
            c_coef = ws_resumo.cell(row=row_t, column=6, value=f"Coeficiente/RMI: {regra['coeficiente']}{rmi_txt}{obs_txt}")
            c_coef.font = font_regular
            c_coef.alignment = align_wrap

            for c in range(1, 9):
                ws_resumo.cell(row=row_t, column=c).border = cell_border
                if elegivel_regra:
                    ws_resumo.cell(row=row_t, column=c).fill = fill_kpi_green

            row_t += 1

    ws_resumo.column_dimensions["A"].width = 28.0
    ws_resumo.column_dimensions["B"].width = 24.0
    ws_resumo.column_dimensions["C"].width = 22.0
    ws_resumo.column_dimensions["D"].width = 20.0
    ws_resumo.column_dimensions["E"].width = 28.86
    ws_resumo.column_dimensions["F"].width = 22.0
    ws_resumo.column_dimensions["G"].width = 26.0
    ws_resumo.column_dimensions["H"].width = 40.0

    # Ordenação das abas
    sheet_order = ["Quadro-Resumo", "Tempo de Contribuição", "RMI", "Parâmetros"]
    wb._sheets = [wb[s] for s in sheet_order if s in wb.sheetnames]
    if "Quadro-Resumo" in wb.sheetnames:
        wb.active = wb["Quadro-Resumo"]
    wb.save(out_path)

def main(argv=None):
    """Lê os argumentos, calcula e grava a planilha previdenciária."""
    parser = argparse.ArgumentParser(
        prog="CLI cnis calcular",
        description="Módulo 2 (Cálculo): recebe o JSON canônico gerado pelo módulo 1 "
                     "(CLI cnis extrair) e produz a planilha previdenciária (.xlsx). Determinístico, sem ingestão/OCR."
    )
    parser.add_argument("input_path", help="Caminho para o JSON canônico (filiado + vínculos + remunerações), gerado por `CLI cnis extrair` ou editado manualmente.")
    parser.add_argument("--der", default=None, help="Data de Entrada do Requerimento / data de corte (formato DD/MM/AAAA).")
    parser.add_argument("--competencia-mps", default=None, help="Competência da Tabela MPS para atualização monetária (formato MM/AAAA).")
    parser.add_argument("--out-dir", default=None, help="Diretório de saída da planilha (.xlsx).")
    parser.add_argument("--prefix", default="", help="Prefixo opcional para o nome do arquivo de saída.")
    parser.add_argument("--ec103-transicao", action="store_true", help="Ativa a análise comparativa das regras da EC 103/2019 no Quadro-Resumo: pontos, idade progressiva, pedágios de 50%% e 100%% e aposentadoria por idade (art. 18 ou 19, conforme a filiação).")
    parser.add_argument("--sexo", choices=["M", "F"], default=None, help="Sexo do segurado (M/F). Obrigatório com --ec103-transicao (não é inferido).")
    parser.add_argument("--expectativa-sobrevida", type=float, default=None, help="Expectativa de sobrevida IBGE (anos) na idade/ano da DER, usada apenas no cálculo do fator previdenciário do Pedágio de 50%%.")

    args = parser.parse_args(argv)

    if args.ec103_transicao and not args.sexo:
        print("Erro: --ec103-transicao exige --sexo {M,F} (não é inferido a partir do nome ou de outro dado).", file=sys.stderr)
        sys.exit(1)

    input_path = os.path.abspath(args.input_path)
    if not os.path.exists(input_path):
        print(f"Erro: Arquivo não encontrado: {input_path}", file=sys.stderr)
        sys.exit(1)

    if os.path.splitext(input_path)[1].lower() != ".json":
        print("Erro: o módulo 2 (cálculo) só aceita .json canônico. Para extrair de .pdf/.txt, rode antes o módulo 1 (CLI cnis extrair).", file=sys.stderr)
        sys.exit(1)

    out_dir = os.path.abspath(args.out_dir) if args.out_dir else os.path.dirname(input_path)
    os.makedirs(out_dir, exist_ok=True)

    base_name = os.path.splitext(os.path.basename(input_path))[0]
    prefix = f"{args.prefix}_" if args.prefix else ""

    print(f"[1/4] Carregando JSON canônico: {input_path}...")
    with open(input_path, "r", encoding="utf-8") as f:
        cnis_data = json.load(f)

    filiado = cnis_data["filiado"]
    vinculos = cnis_data["vinculos"]
    print(f"      Identificado: {filiado.get('nome', '-')} (CPF: {filiado.get('cpf', '-')}) | Total de vínculos: {len(vinculos)}")

    print("[2/4] Carregando índices de atualização monetária do MPS...")
    try:
        tabela_mps = get_mps_indices(args.competencia_mps)
    except MpsIndisponivel as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        sys.exit(1)
    print(f"      Portaria / Ref: {tabela_mps.get('referencia_portaria', tabela_mps.get('competencia_ref', '-'))}")
    if tabela_mps.get("aviso"):
        print(f"      AVISO: {tabela_mps['aviso']}")

    print("[3/4] Calculando tempo de contribuição líquido e sobreposições...")
    vinculos_calc, total_dias, total_dias_pre, total_dias_pos = calcular_vinculos(vinculos, args.der)
    print(f"      Tempo total líquido apurado: {total_dias:,} dias ({dias_para_amd(total_dias)})".replace(",", "."))
    print(f"      Carência: {apurar_carencia(vinculos_calc)} competências")
    dias_simpl, _ = apurar_plano_simplificado(vinculos_calc)
    if dias_simpl:
        print(f"      Plano simplificado sem complementação: {dias_simpl} dias. Tempo para regras de tempo de "
              f"contribuição: {total_dias - dias_simpl} dias ({dias_para_amd(total_dias - dias_simpl)})")
    tempo_especial = apurar_tempo_especial(vinculos_calc)
    if tempo_especial:
        te = tempo_especial
        marco = "sem previsão" if te["data_atingida"] is None else \
            f"{'previsto p/' if te['projetada'] else 'atingido em'} ≈ {format_date_br(te['data_atingida'])}"
        print(f"      Tempo especial (sem conversão): {te['dias_total']} dias ({dias_para_amd(te['dias_total'])}) | "
              f"{te['atividade_anos']} anos {marco}")
    if args.ec103_transicao:
        print("      Análise comparativa de regras de transição EC 103/2019 ativada (--ec103-transicao).")

    print("      Processando salários, concomitâncias (Tema 1070 STJ) e teto RGPS...")
    valores_calc = calcular_valores(vinculos, tabela_mps)
    print(f"      Total de competências consolidadas: {len(valores_calc)}")
    for aviso in avisos_parametros():
        print(f"      AVISO: {aviso}")

    print("[4/4] Gerando planilha Excel...")
    planilha_xlsx = os.path.join(out_dir, f"{prefix}{base_name}_Calculos_Previdenciarios.xlsx")
    gerar_planilha_excel(filiado, vinculos_calc, valores_calc, tabela_mps, planilha_xlsx,
                         ec103_transicao=args.ec103_transicao, sexo=args.sexo,
                         total_dias_pre=total_dias_pre, total_dias_pos=total_dias_pos,
                         expectativa_sobrevida=args.expectativa_sobrevida, der_str=args.der)

    print(f"\nSucesso! Planilha gerada: {planilha_xlsx}")


if __name__ == "__main__":
    sys.exit(main())
