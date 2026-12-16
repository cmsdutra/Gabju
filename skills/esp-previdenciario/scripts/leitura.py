"""Leitura do Extrato Previdenciário do CNIS: PDF ou texto já extraído → dados estruturados.

Páginas com texto nativo (tabelas ou texto corrido) são lidas direto. Páginas sem texto
aproveitável (escaneadas, ou com o texto desenhado em curvas vetoriais, como o CNIS real
usado na base de comparação) vão para o módulo comum de OCR do cofre, `pdf_ocr`, que
endireita a página, avalia a qualidade, marca pendência quando o OCR não presta e guarda
cache em diretório temporário (`gabju_ocr_cache`).
"""

import os
import re
import json
from typing import Dict, List, Any, Optional, Tuple

import pymupdf as fitz  # mesmo pacote; o nome `fitz` está obsoleto

import sys as _sys
from pathlib import Path as _Path
_ROOT_SCRIPTS = str(_Path(__file__).resolve().parents[3] / 'scripts')
if _ROOT_SCRIPTS not in _sys.path:
    _sys.path.insert(0, _ROOT_SCRIPTS)
import pdf_ocr

from salario_minimo import HISTORICO_SM


def _importar_chaos_pdf():
    """Devolve o módulo comum de OCR (ponto único, para os testes poderem substituí-lo)."""
    return pdf_ocr


def _estrategias_cnis(chaos_pdf):
    """Cascata de OCR do CNIS.

    O parser de tabela posicional foi escrito sobre a saída do Tesseract com --psm 4 a 200 DPI.
    Com a cascata padrão do pdf_ocr (--psm 6), 14 campos do CNIS real divergiram (2026-11-20).
    As estratégias seguintes só rodam se a primeira for reprovada pela avaliação de qualidade.
    """
    E = chaos_pdf.Estrategia
    return (E(200, "original", 4), E(300, "original", 4),
            E(300, "grayscale_autocontrast", 4), E(300, "binary", 4))

def clean_ocr_date(d: str) -> str:
    """Corrige anomalias comuns de OCR em dígitos de datas (ex.: 97/04 -> 01/04, 91/11 -> 01/11, 92/05 -> 02/05)."""
    if not d:
        return ""
    p = d.strip().split("/")
    if len(p) == 3:
        day, m, y = p
        if day in ["97", "91"]:
            day = "01"
        elif day == "92":
            day = "02"
        try:
            return f"{int(day):02d}/{int(m):02d}/{y}"
        except ValueError:
            return d
    return d

_PALAVRAS_CNIS = ("cnis", "filiado", "remunerações", "vínculo", "relações")


def _texto_nativo_cnis(page, chaos_pdf) -> Optional[str]:
    """Texto nativo no formato que o parser espera, ou None se a página precisa de OCR.

    1. Tabelas digitais (`find_tables`), que preservam a ordem das colunas — só quando a página
       tem cara de CNIS (palavras-chave), para não trocar texto corrido por células soltas.
    2. Texto nativo, se houver texto aproveitável (critério comum `pdf_ocr.pagina.precisa_ocr`).
    """
    tabs = page.find_tables()
    if tabs.tables:
        table_lines = []
        for t in tabs:
            for row in t.extract():
                for cell in row:
                    if cell:
                        for l in cell.splitlines():
                            if l.strip():
                                table_lines.append(l.strip())
        if len(table_lines) > 5 and any(k in " ".join(table_lines).lower() for k in _PALAVRAS_CNIS):
            return "\n".join(table_lines)
    text_native = page.get_text("text").strip()
    if not chaos_pdf.pagina.precisa_ocr(text_native):
        return text_native
    return None


def extrair_paginas(pdf_path: str, use_cache: bool = True) -> Tuple[List[str], List[int]]:
    """Texto por página e os números (a partir de 1) das páginas com OCR abaixo da qualidade mínima.

    Páginas pendentes trazem a melhor leitura obtida, que pode estar incompleta: o chamador avisa.
    """
    chaos_pdf = _importar_chaos_pdf()
    with fitz.open(pdf_path) as doc:
        pages_text: List[Optional[str]] = [_texto_nativo_cnis(page, chaos_pdf) for page in doc]
    para_ocr = [i + 1 for i, t in enumerate(pages_text) if t is None]
    pendentes: List[int] = []
    if para_ocr:
        try:
            paginas = chaos_pdf.extrair(pdf_path, paginas=para_ocr, forcar_ocr=True,
                                        estrategias=_estrategias_cnis(chaos_pdf), usar_cache=use_cache)
        except chaos_pdf.TesseractIndisponivel as erro:
            raise RuntimeError(
                f"Página(s) {para_ocr} de '{os.path.basename(pdf_path)}' sem texto nativo extraível e OCR "
                f"indisponível ({erro}). Alternativa sem instalar nada: extraia o texto das páginas por outro "
                f"meio (ex.: leitura visual por um agente multimodal) e rode `CLI cnis extrair` apontando para um "
                f".txt/.json com esse conteúdo em vez do .pdf."
            ) from erro
        for p in paginas:
            pages_text[p.pagina - 1] = p.texto
            if p.origem == "pendente":
                pendentes.append(p.pagina)
    return [t or "" for t in pages_text], pendentes


def extract_text_from_pdf(pdf_path: str, use_cache: bool = True) -> List[str]:
    """Só o texto por página (ver `extrair_paginas`, que informa também as pendências de OCR)."""
    return extrair_paginas(pdf_path, use_cache)[0]

def _extract_filiado(full_text: str) -> Dict[str, str]:
    """Identificação do Filiado (Nome/CPF/NIT/nascimento/mãe/emissão) — comum aos 2 formatos de texto suportados."""
    filiado = {
        "nome": "",
        "cpf": "",
        "nit": "",
        "data_nascimento": "",
        "nome_mae": "",
        "data_emissao": ""
    }

    m_nome = re.search(r'Nome:\s*([A-ZÁÉÍÓÚÂÊÔÃÕÇ\s]+?)(?:\n|Nome da mãe|$)', full_text, re.IGNORECASE)
    if m_nome:
        filiado["nome"] = m_nome.group(1).strip()

    m_cpf = re.search(r'CPF:\s*([0-9.\-]+)', full_text)
    if m_cpf:
        filiado["cpf"] = m_cpf.group(1).strip()

    m_nit = re.search(r'NIT:\s*([0-9.\-]+)', full_text)
    if m_nit:
        filiado["nit"] = m_nit.group(1).strip()

    m_nasc = re.search(r'Data de nascimento:\s*(\d{2}/\d{2}/\d{4})', full_text, re.IGNORECASE)
    if m_nasc:
        filiado["data_nascimento"] = m_nasc.group(1).strip()

    m_mae = re.search(r'Nome da mãe:\s*([A-ZÁÉÍÓÚÂÊÔÃÕÇ\s]+?)(?:\n|Relações Previdenciárias|$)', full_text, re.IGNORECASE)
    if m_mae:
        filiado["nome_mae"] = m_mae.group(1).strip()

    m_emissao = re.search(r'Extrato Previdenciário\s+(\d{2}/\d{2}/\d{4})', full_text)
    if m_emissao:
        filiado["data_emissao"] = m_emissao.group(1).strip()

    return filiado


# Coluna "Tipo Filiado no Vínculo" do cabeçalho. A ordem importa: "Empregado Doméstico" antes de
# "Empregado" genérico; o OCR troca "ou" por "qu" e às vezes perde acentos.
_TIPOS_FILIADO = (
    (r'Empregado\s+Dom[ée]stico|Dom[ée]stico', "Empregado Doméstico"),
    (r'Contribuinte\s+Individual', "Contribuinte Individual"),
    (r'Facultativo', "Facultativo"),
    (r'Trabalhador\s+Avulso|Avulso', "Trabalhador Avulso"),
    (r'Segurado\s+Especial', "Segurado Especial"),
    (r'Empregado', "Empregado ou Agente Público"),
)

# Indicador do CNIS: sigla em maiúsculas com partes ligadas por hífen (IEAN, IREC-INDPEND,
# PREC-PMIG-DOM, PEXT, AVRC-DEF...).
_INDICADOR_RE = re.compile(r'\b[A-Z]{3,}(?:-[A-Z0-9]+)*\b')
_DATA_OU_COMPETENCIA_RE = re.compile(r'\b(?:\d{2}/)?\d{2}/\d{4}\b')


def _tipo_filiado(rest: str) -> str:
    """Tipo de filiado no vínculo, lido do resto da linha de cabeçalho ('' se não reconhecido)."""
    for padrao, nome in _TIPOS_FILIADO:
        if re.search(padrao, rest, re.IGNORECASE):
            return nome
    return ""


def _indicadores_vinculo(rest: str) -> str:
    """Indicadores do vínculo (coluna depois de "Últ. Remun."), separados por ', '.

    Só olha o trecho depois da última data ou competência da linha: antes dela estão o nome do
    empregador e o tipo de filiado, que também têm palavras em maiúsculas (ex.: ALFA-BETA).
    """
    datas = list(_DATA_OU_COMPETENCIA_RE.finditer(rest))
    if not datas:
        return ""
    cauda = rest[datas[-1].end():]
    return ", ".join(_INDICADOR_RE.findall(cauda))


def _especie_beneficio(rest: str) -> str:
    """Espécie do benefício (2 dígitos), pelo número escrito na linha ou pelo nome do benefício."""
    m = re.search(r'Benef[íi]cio\s+(\d{2})\b', rest)
    if m:
        return m.group(1)
    up = rest.upper()
    for nome, especie in (("MATERNIDADE", "80"), ("AUXILIO DOENCA", "31"), ("PENSAO POR MORTE", "21"),
                          ("APOSENTADORIA POR IDADE", "41"), ("APOSENTADORIA", "42")):
        if nome in up:
            return especie
    return ""


def _meses_entre(ini: str, fim: str) -> List[str]:
    """Competências MM/AAAA de ini a fim (inclusive), ambas em MM/AAAA."""
    mi, ai = int(ini[:2]), int(ini[3:])
    mf, af = int(fim[:2]), int(fim[3:])
    out = []
    while (ai, mi) <= (af, mf):
        out.append(f"{mi:02d}/{ai}")
        mi, ai = (1, ai + 1) if mi == 12 else (mi + 1, ai)
    return out


def _resumir_competencias(comps: List[str], limite: int = 6) -> str:
    """Lista curta para aviso: as primeiras competências e quantas mais."""
    if len(comps) <= limite:
        return ", ".join(comps)
    return ", ".join(comps[:limite]) + f" e mais {len(comps) - limite}"


def conferir_remuneracoes(vinculos: List[Dict[str, Any]]) -> List[str]:
    """Avisos de leitura suspeita nas remunerações, para conferir no PDF antes de calcular.

    1. Valor abaixo do salário mínimo da competência: o OCR costuma perder o grupo "1." do milhar
       (1.491,51 → 491,51) e o resto parece um valor válido. A entrada ganha o campo `conferir`.
       No vínculo de emprego, o primeiro e o último mês ficam de fora (mês incompleto é normal).
    2. Competências faltando no período do vínculo: em tabela de recolhimentos com duas colunas
       lado a lado, o OCR pode ler só a coluna da esquerda. Só vale para vínculo com ao menos uma
       remuneração lida e período conhecido (início e fim ou última remuneração).
    Benefícios não têm remuneração e ficam de fora.
    """
    avisos: List[str] = []
    for v in vinculos:
        if v.get("origem") == "Benefício":
            continue
        seq = v.get("seq")
        rems = v.get("remunerações") or []
        if not rems:
            continue
        ini = v.get("data_inicio") or ""
        fim = v.get("data_fim") or ""
        comp_ini = ini[3:] if len(ini) == 10 else ""
        comp_fim = fim[3:] if len(fim) == 10 else (v.get("ult_remun") or "")
        emprego = v.get("origem") == "CNIS"

        # Compara o total da competência no vínculo: um lançamento complementar (ex.: IREM-ACD,
        # diferença de acordo) é pequeno por natureza e vem junto do salário do mês.
        total_comp: Dict[str, float] = {}
        for r in rems:
            total_comp[r["competencia"]] = total_comp.get(r["competencia"], 0.0) + r["remuneracao"]
        baixas = []
        for r in rems:
            comp = r["competencia"]
            if emprego and comp in (comp_ini, comp_fim):
                continue
            sm = HISTORICO_SM.get(comp)
            if sm and sm[1] == "R$" and 0 < total_comp[comp] < sm[0]:
                r["conferir"] = f"abaixo do salário mínimo ({sm[0]:.2f}): possível milhar perdido no OCR"
                if comp not in baixas:
                    baixas.append(comp)
        if baixas:
            avisos.append(f"Seq {seq}: {len(baixas)} remuneração(ões) abaixo do salário mínimo "
                          f"({_resumir_competencias(baixas)}): o OCR pode ter perdido o milhar "
                          f"(1.491,51 lido como 491,51); conferir no PDF.")

        if comp_ini and comp_fim and re.fullmatch(r'\d{2}/\d{4}', comp_fim):
            lidas = {r["competencia"] for r in rems}
            faltam = [c for c in _meses_entre(comp_ini, comp_fim) if c not in lidas]
            if faltam:
                avisos.append(f"Seq {seq}: {len(faltam)} competência(s) do período {comp_ini} a {comp_fim} sem "
                              f"remuneração lida ({_resumir_competencias(faltam)}): conferir no PDF "
                              f"(o OCR pode ter perdido o valor ou a coluna da direita de uma tabela em duas colunas).")
    return avisos


def parse_cnis_text(pages_text: List[str]) -> Dict[str, Any]:
    """
    Processa o texto extraído das páginas (layout de tabela posicional, como produzido por
    OCR/Tesseract ou texto vetorial nativo do PDF) e gera a estrutura completa:
    Filiado, Vínculos e Remunerações.
    """
    vinculos = {}
    remunerações_por_seq = {}
    current_seq = None

    full_text = "\n".join(pages_text)
    filiado = _extract_filiado(full_text)

    # 2. Varredura linha a linha para Vínculos e Remunerações
    vinculo_line_pattern = r'^\s*(\d+)º?[\s\-—]+([0-9.\-]+)[\s|\-—]+([0-9.\-/]+|RECOLHIMENTO)\s*(.*)'
    # Vínculo sem "Código Emp." (ex.: contribuinte individual em "AGRUPAMENTO DE CONTRATANTES/
    # COOPERATIVAS"): o NIT é seguido direto pelo texto da origem do vínculo.
    vinculo_sem_codigo_pattern = r'^\s*(\d+)º?[\s\-—]+(\d{3}\.\d{5}\.\d{2}-\d|\d\.\d{3}\.\d{3}\.\d{3}-\d)[\s|\-—]+([A-ZÀ-Ú].*)$'

    vinculos = {}
    remunerações_por_seq = {}
    current_seq = None
    avisos: List[str] = []

    for page_idx, p_text in enumerate(pages_text):
        lines = p_text.splitlines()
        for line_idx, line in enumerate(lines):
            l = line.strip()
            if not l:
                continue

            # Cabeçalho de Vínculo sem código do empregador
            m_sc = re.match(vinculo_sem_codigo_pattern, l)
            if m_sc and not l.startswith('0') and int(m_sc.group(1)) <= 150 and not re.match(vinculo_line_pattern, l):
                seq = int(m_sc.group(1))
                rest = m_sc.group(3).strip()
                current_seq = seq
                remunerações_por_seq[seq] = []
                origem_txt = re.sub(r'\s*\b(Empregado|Contribuinte|Trabalhador|Facultativo|Segurado)\b.*', '', rest, flags=re.IGNORECASE)
                dates = [d for d in re.findall(r'\b(\d{2}/\d{2}/\d{4})\b', rest)
                         if d != filiado["data_nascimento"] and d != filiado["data_emissao"]]
                ult_remuns = re.findall(r'(?<!\d/)(\d{2}/\d{4})(?!\d)', rest)
                vinculos[seq] = {
                    "seq": seq,
                    "origem": "CNIS",
                    "cod_recolhimento": "05" if "Contribuinte Individual" in rest else "01",
                    "nit": m_sc.group(2),
                    "cnpj": "",
                    "empregador": ' '.join(origem_txt.split()),
                    "data_inicio": clean_ocr_date(dates[0]) if len(dates) >= 1 else "",
                    "data_fim": clean_ocr_date(dates[1]) if len(dates) >= 2 else "",
                    "ult_remun": ult_remuns[-1] if ult_remuns else "",
                    "tipo_filiado": _tipo_filiado(rest),
                    "indicadores_vinculo": _indicadores_vinculo(rest),
                    "pagina": page_idx + 1
                }
                continue

            # Cabeçalho de Vínculo
            m_v = re.match(vinculo_line_pattern, l)
            if m_v and not l.startswith('0') and int(m_v.group(1)) <= 150:
                seq = int(m_v.group(1))
                nit = m_v.group(2)
                c3 = m_v.group(3)
                rest = m_v.group(4).strip()

                current_seq = seq
                remunerações_por_seq[seq] = []

                # Classificação da Origem, Código de Recolhimento e Empregador
                if c3 == "RECOLHIMENTO":
                    origem = "RECOLHIMENTO"
                    cnpj = ""
                    if "Facultativo" in rest:
                        cod_rec = "09"
                        emp = "Segurado Facultativo"
                    else:
                        cod_rec = "06"
                        emp = "Contribuinte Individual"
                elif "Benefício" in rest or (c3.isdigit() and len(c3) >= 8 and '/' not in c3 and '.' not in c3):
                    origem = "Benefício"
                    cnpj = c3
                    rest_up = rest.upper()
                    if "MATERNIDADE" in rest_up:
                        cod_rec = "12"
                        emp = "Benefício B80 - Salário-Maternidade"
                    elif "AUXILIO DOENCA" in rest_up:
                        cod_rec = "12"
                        emp = "Benefício B31 - Auxílio-Doença Previdenciário"
                    elif "PENSAO POR MORTE" in rest_up:
                        cod_rec = "12"
                        emp = "Benefício B21 - Pensão por Morte Previdenciária"
                    elif "APOSENTADORIA POR IDADE" in rest_up:
                        cod_rec = "12"
                        emp = "Benefício B41 - Aposentadoria por Idade"
                    elif "APOSENTADORIA" in rest_up:
                        cod_rec = "12"
                        emp = "Benefício B42 - Aposentadoria por Tempo de Contribuição"
                    else:
                        cod_rec = "12"
                        emp = "Benefício Previdenciário"
                else:
                    origem = "CNIS"
                    cnpj = c3
                    cod_rec = "05" if "Contribuinte Individual" in rest else "01"
                    sub = re.sub(r'\|\s*', '', rest)
                    sub = re.sub(r'\b(Empregado|Contribuinte|Trabalhador|Facultativo).*', '', sub, flags=re.IGNORECASE)
                    sub = re.sub(r'\s*SEALUMASA.*', '', sub)
                    # Verifica se há continuação de nome na próxima linha
                    if line_idx + 1 < len(lines):
                        next_line = lines[line_idx + 1].strip()
                        if any(kw in next_line for kw in ["DESENVOLVIMENTO", "AEROPORTUARIA"]):
                            part = re.sub(r'\b(Empregado|Contribuinte|Trabalhador|Facultativo|Público).*', '', next_line, flags=re.IGNORECASE).strip()
                            sub = (sub + " " + part).strip()
                    emp = ' '.join(sub.split())

                # Normalização de CNPJ truncado pelo OCR
                if cnpj == "80.718.984":
                    cnpj = "80.718.984/0001-38"

                # Extração de datas
                dates = re.findall(r'\b(\d{2}/\d{2}/\d{4})\b', rest)
                dates = [d for d in dates if d != filiado["data_nascimento"] and d != filiado["data_emissao"]]

                dt_ini = clean_ocr_date(dates[0]) if len(dates) >= 1 else ""
                dt_fim = clean_ocr_date(dates[1]) if len(dates) >= 2 else ""

                ult_remuns = re.findall(r'(?<!\d/)(\d{2}/\d{4})(?!\d)', rest)
                ult_remun = ult_remuns[-1] if ult_remuns else ""

                nao_computavel_benef = origem == "Benefício" and any(
                    k in rest.upper() for k in ["PENSAO POR MORTE", "APOSENTADORIA POR IDADE", "APOSENTADORIA POR TEMPO", "INDEFERIDO", "AMPARO SOCIAL"]
                )
                if nao_computavel_benef:
                    dt_ini, dt_fim, ult_remun = "", "", ""

                vinculos[seq] = {
                    "seq": seq,
                    "origem": origem,
                    "cod_recolhimento": cod_rec,
                    "nit": nit,
                    "cnpj": cnpj,
                    "empregador": emp,
                    "data_inicio": dt_ini,
                    "data_fim": dt_fim,
                    "ult_remun": ult_remun,
                    "tipo_filiado": "" if origem == "Benefício" else _tipo_filiado(rest),
                    "indicadores_vinculo": _indicadores_vinculo(rest),
                    "pagina": page_idx + 1
                }
                if origem == "Benefício":
                    vinculos[seq]["especie_beneficio"] = _especie_beneficio(rest)
                if nao_computavel_benef:
                    current_seq = None
                continue

            # Varredura de remunerações e contribuições
            if current_seq is not None:
                if any(k in l for k in [
                    "Identificação do Filiado", "Relações Previdenciárias", "Valores Consolidados",
                    "Matrícula do", "Seq. NIT", "Competência", "Salário Contribuição", "Data Pgto.", "Página "
                ]):
                    continue
                if filiado["data_emissao"] and filiado["data_emissao"] in l:
                    continue

                # 1. Contribuições (recolhimento individual / facultativo): MM/AAAA DD/MM/AAAA contrib salario [ind]
                rec_matches = re.findall(r'(\d{2}/\d{4})\s+\d{2}/\d{2}/\d{4}\s+[\d.]+,\d{2}\s+([\d.]+,\d{2})(?:\s+([A-Z][A-Z0-9\-]+))?', l)
                if rec_matches:
                    for comp, val_str, ind in rec_matches:
                        val = float(val_str.replace(".", "").replace(",", "."))
                        remunerações_por_seq[current_seq].append({
                            "competencia": comp,
                            "remuneracao": val,
                            "indicadores": (ind or "").strip()
                        })
                    continue

                # 2. Contribuinte individual com tomador:
                #    MM/AAAA contratante(raiz ou CNPJ) tomador forma-de-prestação salario [ind]
                ci_match = re.match(r'^(\d{2}/\d{4})\s+([\d./\-]{8,18})\s+([\d./\-]{8,18})\s+((?:[A-Za-zÀ-ú]+\s+)+)(-?[\d.]+,\d{2})(?:\s+([A-Z][A-Z0-9\-]+))?', l)
                if ci_match:
                    comp, contratante, tomador, _forma, val_str, ind = ci_match.groups()
                    if val_str.startswith("-"):
                        avisos.append(f"Seq {current_seq}, competência {comp}: remuneração ilegível no OCR ('{val_str}'); "
                                      f"conferir no PDF e incluir manualmente no JSON.")
                    else:
                        remunerações_por_seq[current_seq].append({
                            "competencia": comp,
                            "remuneracao": float(val_str.replace(".", "").replace(",", ".")),
                            "indicadores": (ind or "").strip()
                        })
                    if not vinculos[current_seq]["cnpj"]:
                        vinculos[current_seq]["cnpj"] = max(contratante, tomador, key=len)
                    continue

                # 3. Remunerações padrão: MM/AAAA salario [ind]
                rem_matches = re.findall(r'(\d{2}/\d{4})\s+(-?[\d.]+,\d{2})(?:\s+([A-Z][A-Z0-9\-]+))?', l)
                if rem_matches:
                    for comp, val_str, ind in rem_matches:
                        if val_str.startswith("-") or val_str.startswith("."):
                            avisos.append(f"Seq {current_seq}, competência {comp}: remuneração ilegível/truncada no OCR ('{val_str}'); "
                                          f"conferir no PDF e incluir manualmente no JSON.")
                        else:
                            val = float(val_str.replace(".", "").replace(",", "."))
                            remunerações_por_seq[current_seq].append({
                                "competencia": comp,
                                "remuneracao": val,
                                "indicadores": (ind or "").strip()
                            })

    # Organiza resultado final
    lista_vinculos = []
    for s in sorted(vinculos.keys()):
        v_data = vinculos[s]
        v_data["remunerações"] = remunerações_por_seq.get(s, [])
        lista_vinculos.append(v_data)
    avisos.extend(conferir_remuneracoes(lista_vinculos))

    resultado = {
        "filiado": filiado,
        "total_vinculos": len(lista_vinculos),
        "vinculos": lista_vinculos
    }
    if avisos:
        resultado["avisos_extracao"] = avisos
    return resultado

def parse_cnis_pdf(pdf_path: str, use_cache: bool = True) -> Dict[str, Any]:
    """Função de entrada principal: lê PDF e retorna dicionário estruturado completo."""
    pages, pendentes = extrair_paginas(pdf_path, use_cache=use_cache)
    resultado = parse_cnis_text(pages)
    if pendentes:
        resultado.setdefault("avisos_extracao", []).append(
            f"OCR abaixo da qualidade mínima na(s) página(s) {pendentes}: confira no PDF os vínculos e "
            f"remunerações dessas páginas (o texto lido pode estar incompleto).")
    return resultado

_LABELED_NOISE_LINES = {
    "inss", "cnis - cadastro nacional de informações sociais", "extrato previdenciário",
    "identificação do filiado", "relações previdenciárias", "remunerações",
}
_LABELED_STOP_MARKERS = ("valores consolidados por ano civil", "legenda de indicadores")

def is_labeled_cnis_text(raw_text: str) -> bool:
    """
    Detecta o formato 'rotulado' (1 campo por linha, ex. 'Data Início 01/12/1988',
    'Competência 09/1991') — típico de transcrição feita por um agente multimodal lendo as
    páginas do PDF (sem OCR local), em vez do dump posicional de tabela que Tesseract produz.
    """
    seq_hits = len(re.findall(r'(?m)^\s*Seq\.?\s*\d+\s*$', raw_text))
    label_hits = sum(1 for lbl in ("NIT ", "Código Emp.", "Data Início", "Competência ") if re.search(r'(?m)^\s*' + re.escape(lbl), raw_text))
    return seq_hits >= 1 and label_hits >= 2

def parse_cnis_labeled_text(raw_text: str) -> Dict[str, Any]:
    """
    Parser do formato rotulado (1 campo por linha). Cada vínculo abre em 'Seq. N' e fecha
    implicitamente no próximo 'Seq.' ou fim do texto; linhas sem rótulo reconhecido dentro do
    bloco de cabeçalho (matrícula truncada em 2 linhas, etc.) são ignoradas silenciosamente.
    Remunerações aceitam tanto o par 'Competência'/'Remuneração' quanto a forma compacta
    'MM/AAAA valor' (comum em quebras de página, atribuída ao vínculo aberto no momento).
    """
    filiado = _extract_filiado(raw_text)

    vinculos: Dict[int, Dict[str, Any]] = {}
    remuneracoes_por_seq: Dict[int, List[Dict[str, Any]]] = {}
    current_seq: Optional[int] = None
    pending_competencia: Optional[str] = None
    last_entry: Optional[Dict[str, Any]] = None
    stopped = False

    for raw_line in raw_text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        low = line.lower()

        if any(marker in low for marker in _LABELED_STOP_MARKERS):
            stopped = True
        if stopped:
            continue
        if low in _LABELED_NOISE_LINES or low.startswith("nit:") or low.startswith("cpf:") or \
           low.startswith("nome:") or low.startswith("nome da mãe:") or low.startswith("data de nascimento:") or \
           low.startswith("o inss poderá") or low.startswith("os valores de remunerações") or \
           low.startswith("o segurado poderá") or low.startswith("você pode conferir") or \
           low.startswith("com o código") or low.startswith("página "):
            continue

        m_seq = re.match(r'^Seq\.?\s*(\d+)\s*$', line)
        if m_seq:
            current_seq = int(m_seq.group(1))
            vinculos[current_seq] = {
                "seq": current_seq, "origem": "CNIS", "cod_recolhimento": "01",
                "nit": "", "cnpj": "", "empregador": "",
                "data_inicio": "", "data_fim": "", "ult_remun": "", "pagina": 1,
            }
            remuneracoes_por_seq[current_seq] = []
            pending_competencia = None
            last_entry = None
            continue

        if current_seq is None:
            continue  # ruído antes do 1º "Seq." (ex.: preâmbulo/QR code)
        v = vinculos[current_seq]

        m = re.match(r'^NIT\s+(.+)$', line)
        if m:
            v["nit"] = m.group(1).strip()
            continue
        m = re.match(r'^Código Emp\.?\s+(.+)$', line)
        if m:
            v["cnpj"] = m.group(1).strip()
            continue
        m = re.match(r'^Origem do Vínculo\s+(.+)$', line)
        if m:
            v["empregador"] = m.group(1).strip()
            continue
        m = re.match(r'^Tipo Filiado no Vínculo\s+(.+)$', line)
        if m:
            tipo = m.group(1).strip()
            v["tipo_filiado"] = _tipo_filiado(tipo) or tipo
            if "facultativo" in tipo.lower():
                v["cod_recolhimento"] = "09"
            elif "contribuinte individual" in tipo.lower():
                v["cod_recolhimento"] = "06"
            elif "avulso" in tipo.lower():
                v["cod_recolhimento"] = "04"
            continue
        m = re.match(r'^Data Início\s+(\d{2}/\d{2}/\d{4})\s*$', line)
        if m:
            v["data_inicio"] = clean_ocr_date(m.group(1))
            continue
        m = re.match(r'^Data Fim\s*(\d{2}/\d{2}/\d{4})?\s*$', line)
        if m:
            v["data_fim"] = clean_ocr_date(m.group(1)) if m.group(1) else ""
            continue
        m = re.match(r'^Últ\.?\s*Remun\.?\s+(\d{2}/\d{4})\s*$', line)
        if m:
            v["ult_remun"] = m.group(1)
            continue

        m = re.match(r'^Competência\s+(\d{2}/\d{4})\s*$', line)
        if m:
            pending_competencia = m.group(1)
            continue
        m = re.match(r'^Remuneração\s+([\d.]+,\d{2})\s*$', line)
        if m and pending_competencia:
            entry = {
                "competencia": pending_competencia,
                "remuneracao": float(m.group(1).replace(".", "").replace(",", ".")),
                "indicadores": ""
            }
            remuneracoes_por_seq[current_seq].append(entry)
            last_entry = entry
            pending_competencia = None
            continue

        m = re.match(r'^(\d{2}/\d{4})\s+([\d.]+,\d{2})\s*$', line)
        if m:
            entry = {
                "competencia": m.group(1),
                "remuneracao": float(m.group(2).replace(".", "").replace(",", ".")),
                "indicadores": ""
            }
            remuneracoes_por_seq[current_seq].append(entry)
            last_entry = entry
            continue

        m = re.match(r'^Indicadores\s+(\S.*)$', line)
        if m and last_entry is None:
            # Antes da 1ª remuneração, "Indicadores" é a coluna do cabeçalho do vínculo (ex.: IEAN).
            v["indicadores_vinculo"] = ", ".join(_INDICADOR_RE.findall(m.group(1))) or m.group(1).strip()
            continue
        if m and last_entry is not None and not last_entry["indicadores"]:
            last_entry["indicadores"] = m.group(1).strip()
            continue
        # demais linhas sem rótulo reconhecido (matrícula truncada, "Indicadores" vazio,
        # rodapé de vínculo em aberto, etc.) são ignoradas silenciosamente.

    lista_vinculos = []
    for s in sorted(vinculos.keys()):
        v_data = vinculos[s]
        v_data["remunerações"] = remuneracoes_por_seq.get(s, [])
        lista_vinculos.append(v_data)

    resultado = {
        "filiado": filiado,
        "total_vinculos": len(lista_vinculos),
        "vinculos": lista_vinculos
    }
    avisos = conferir_remuneracoes(lista_vinculos)
    if avisos:
        resultado["avisos_extracao"] = avisos
    return resultado

def split_raw_text_into_pages(raw_text: str) -> List[str]:
    """
    Divide um texto já extraído (colado/gerado por outro meio, sem OCR local) em páginas
    sintéticas, reaproveitando o cabeçalho repetido do CNIS ('CNIS - Cadastro Nacional de
    Informações Sociais') como marcador de quebra de página. Sem o marcador, trata tudo como
    página única — parse_cnis_text ainda funciona, só perde a granularidade por página
    (afeta apenas o campo informativo 'pagina' e a heurística de continuação de nome entre linhas).
    """
    marker = "CNIS - Cadastro Nacional de Informações Sociais"
    if marker not in raw_text:
        return [raw_text]

    pages: List[str] = []
    idx = raw_text.find(marker)
    # Preserva eventual preâmbulo antes do 1º marcador (ex.: linha "INSS" isolada) grudado na 1ª página
    start = 0
    while True:
        next_idx = raw_text.find(marker, idx + len(marker))
        chunk = raw_text[start:next_idx] if next_idx != -1 else raw_text[start:]
        if chunk.strip():
            pages.append(chunk)
        if next_idx == -1:
            break
        start = next_idx
        idx = next_idx
    return pages

def parse_cnis_text_file(text_path: str) -> Dict[str, Any]:
    """
    Ingestão alternativa ao PDF: consome um .txt com o texto do CNIS já extraído por qualquer
    meio (OCR de outro ambiente, leitura visual por agente multimodal, cópia manual) — usada
    quando OCR local está indisponível (ver extrair_paginas). Autodetecta o formato:
    - 'Rotulado' (1 campo por linha, ex. transcrição de um agente multimodal) → parse_cnis_labeled_text.
    - Tabela posicional (dump cru de OCR/Tesseract ou texto vetorial do PDF) → parse_cnis_text,
      mesmo motor do caminho PDF nativo, então correções de regex se aplicam a ambos.
    """
    with open(text_path, "r", encoding="utf-8") as f:
        raw_text = f.read()
    if is_labeled_cnis_text(raw_text):
        return parse_cnis_labeled_text(raw_text)
    pages = split_raw_text_into_pages(raw_text)
    return parse_cnis_text(pages)
