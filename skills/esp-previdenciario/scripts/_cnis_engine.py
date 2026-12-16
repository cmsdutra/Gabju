"""Núcleo determinístico de cálculo previdenciário a partir do JSON canônico do CNIS.

A interface pública é ``analisar_cnis.py``. Este módulo não faz ingestão, não gera
documentos e não oferece saída tabular: concentra apenas as funções de cálculo.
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

from salario_minimo import get_salario_minimo, get_teto_rgps, format_currency_br, avisos_competencia, avisos_parametros
from mps_indices import get_mps_indices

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

def gerar_planilha_excel(*args: Any, **kwargs: Any) -> None:
    """Compatibilidade defensiva: esta variante nunca produz planilhas."""
    raise RuntimeError("Geração de planilha desabilitada nesta skill; use analisar_cnis.py.")
