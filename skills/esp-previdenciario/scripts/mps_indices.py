"""Índices oficiais do Ministério da Previdência Social: download, leitura e cache.

Tabela de atualização monetária dos salários-de-contribuição para apuração do
salário-de-benefício (art. 33 do Decreto 3.048/99).

Onde ficam as tabelas:
- `references/.cache/` — tabelas já conferidas, versionadas no git (só leitura aqui);
- diretório temporário (`gabju_cnis_cache/mps`) — downloads novos do portal (recriáveis).

Falta de tabela é erro explícito (`MpsIndisponivel`): o cálculo nunca segue com fatores vazios
nem troca a competência pedida por outra.
"""

import os
import re
import json
import urllib.request
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional, Any

from parametros_externos import diretorio_cache

MPS_URL = "https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/legislacao/indice-de-atualizacao-das-contribuicoes-para-calculo-do-salario-de-beneficio"


class MpsIndisponivel(RuntimeError):
    """Tabela de fatores do MPS não encontrada no portal nem nas pastas locais."""


def pasta_tabelas_versionadas() -> str:
    """Tabelas conferidas que acompanham o cofre: `references/.cache/`."""
    return os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "references", ".cache")


def pasta_cache_mps() -> str:
    """Downloads novos do portal: `<pasta de cache do motor>/mps`."""
    return os.path.join(diretorio_cache(), "mps")


def get_available_mps_tables() -> List[Dict[str, str]]:
    """
    Varre a página do Ministério da Previdência Social e retorna a lista de tabelas disponíveis ordenadas por competência (mais recente primeiro).
    """
    req = urllib.request.Request(MPS_URL, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
    except Exception as e:
        return []

    # Busca links com padrão fatores_de_atualizacao_MM_AAAA_art_33.xlsx
    pattern = r'href=["\']([^"\']*fatores_de_atualizacao[_-](\d{2})_(\d{4})[^"\']*\.xlsx)["\']'
    matches = re.findall(pattern, html, re.IGNORECASE)
    results = []
    seen = set()
    for url, m, y in matches:
        comp = f"{int(m):02d}/{y}"
        if comp not in seen:
            seen.add(comp)
            results.append({
                "competencia": comp,
                "ano": int(y),
                "mes": int(m),
                "url": url
            })
    
    # Ordenar decrescente (ano desc, mes desc)
    results.sort(key=lambda x: (x["ano"], x["mes"]), reverse=True)
    return results

def parse_mps_xlsx(xlsx_path: str) -> Dict[str, Any]:
    """
    Analisa deterministicamente o arquivo .xlsx oficial do MPS usando zipfile e XML (sem dependências externas).
    Retorna metadados (referência, portaria) e dicionário { 'MM/AAAA': fator_float }.
    """
    with zipfile.ZipFile(xlsx_path, "r") as z:
        # 1. Carregar sharedStrings se existirem
        shared_strings = []
        if "xl/sharedStrings.xml" in z.namelist():
            tree_ss = ET.fromstring(z.read("xl/sharedStrings.xml"))
            ns = {"ns": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
            for si in tree_ss.findall("ns:si", ns):
                t = si.find("ns:t", ns)
                shared_strings.append(t.text if (t is not None and t.text is not None) else "")

        # 2. Carregar sheet1.xml
        sheet = ET.fromstring(z.read("xl/worksheets/sheet1.xml"))
        ns = {"ns": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

        rows = sheet.findall(".//ns:row", ns)
        portaria_info = ""
        ref_mes = ""
        fatores = {}

        for row in rows:
            cells = row.findall("ns:c", ns)
            row_vals = []
            for c in cells:
                t_attr = c.attrib.get("t")
                v = c.find("ns:v", ns)
                val = v.text if v is not None else ""
                if t_attr == "s" and val.isdigit():
                    idx = int(val)
                    val = shared_strings[idx] if idx < len(shared_strings) else ""
                row_vals.append(val)

            if not row_vals:
                continue

            # Captura cabeçalho de Portaria / Referência
            for val_str in row_vals:
                if "Portaria" in val_str or "Mês de Referência" in val_str:
                    portaria_info = val_str.strip()

            # Captura linhas de dados
            c0 = row_vals[0].strip() if len(row_vals) > 0 else ""
            c1 = row_vals[1].strip() if len(row_vals) > 1 else ""

            if c0.isdigit() and c1:
                try:
                    # Data serial do Excel (1899-12-30 + dias)
                    dt = datetime(1899, 12, 30) + timedelta(days=int(c0))
                    comp_key = dt.strftime("%m/%Y")
                    fator_val = float(c1.replace(",", "."))
                    fatores[comp_key] = fator_val
                except Exception:
                    pass

        return {
            "referencia_portaria": portaria_info,
            "total_competencias": len(fatores),
            "fatores": fatores
        }

def get_mps_indices(competencia_ref: Optional[str] = None, cache_dir: Optional[str] = None) -> Dict[str, Any]:
    """
    Obtém a tabela de índices MPS.
    Se competencia_ref for omitida, busca a mais recente disponível.
    Lê primeiro o cache de downloads e as tabelas versionadas; só consulta o portal se faltar.

    - Competência pedida e não encontrada (local nem portal) → `MpsIndisponivel`.
    - Sem competência pedida e portal fora do ar → usa a tabela local mais recente e devolve
      o motivo em `aviso` (o chamador o mostra); sem nenhuma tabela local → `MpsIndisponivel`.
    """
    if cache_dir is None:
        cache_dir = pasta_cache_mps()
    versionadas = pasta_tabelas_versionadas()
    leitura = [cache_dir] + ([versionadas] if os.path.isdir(versionadas) else [])
    try:
        os.makedirs(cache_dir, exist_ok=True)
    except OSError:
        pass

    def _ler_cache(nome: str) -> Optional[Dict[str, Any]]:
        for pasta in leitura:
            caminho = os.path.join(pasta, nome)
            if os.path.exists(caminho):
                with open(caminho, "r", encoding="utf-8") as f:
                    return json.load(f)
        return None

    # 1. Verificar se já existe em cache
    if competencia_ref:
        em_cache = _ler_cache(f"fatores_mps_{competencia_ref.replace('/', '_')}.json")
        if em_cache is not None:
            return em_cache

    # 2. Descobrir tabelas no portal ou usar mais recente
    tables = get_available_mps_tables()
    target_table = None

    if competencia_ref:
        for t in tables:
            if t["competencia"] == competencia_ref:
                target_table = t
                break
    elif tables:
        target_table = tables[0] # mais recente

    if target_table:
        comp_clean = target_table["competencia"].replace("/", "_")
        em_cache = _ler_cache(f"fatores_mps_{comp_clean}.json")
        if em_cache is not None:
            return em_cache

        cache_json = os.path.join(cache_dir, f"fatores_mps_{comp_clean}.json")
        cache_xlsx = os.path.join(cache_dir, f"fatores_mps_{comp_clean}.xlsx")
        try:
            req = urllib.request.Request(target_table["url"], headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                with open(cache_xlsx, "wb") as f_out:
                    f_out.write(resp.read())
            
            data = parse_mps_xlsx(cache_xlsx)
            if not data["fatores"]:
                # Planilha sem fatores = formato mudou no portal; não grava cache vazio.
                raise ValueError(f"planilha {os.path.basename(cache_xlsx)} sem fatores reconhecíveis")
            data["competencia_ref"] = target_table["competencia"]
            data["url_fonte"] = target_table["url"]

            with open(cache_json, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

            return data
        except Exception as e:
            falha_download = f"{type(e).__name__}: {e}"
    else:
        falha_download = None

    if competencia_ref:
        motivo = (f"falha no download ({falha_download})" if falha_download
                  else "competência não listada no portal do MPS (ou portal inacessível)")
        raise MpsIndisponivel(
            f"Tabela MPS {competencia_ref} indisponível: {motivo}. Pastas consultadas: {', '.join(leitura)}. "
            "Omita --competencia-mps para usar a mais recente ou baixe a tabela do portal.")

    # 3. Fallback: cache JSON mais recente (por ano/mês, não pelo nome do arquivo) entre as pastas
    def _ano_mes(caminho: str) -> Tuple[int, int]:
        m = re.match(r"fatores_mps_(\d{2})_(\d{4})\.json$", os.path.basename(caminho))
        return (int(m.group(2)), int(m.group(1))) if m else (0, 0)

    cached_files = []
    for pasta in leitura:
        if os.path.isdir(pasta):
            cached_files += [os.path.join(pasta, f) for f in os.listdir(pasta)
                             if f.startswith("fatores_mps_") and f.endswith(".json")]
    if cached_files:
        cached_files.sort(key=_ano_mes, reverse=True)
        with open(cached_files[0], "r", encoding="utf-8") as f:
            data = json.load(f)
        motivo = f"falha no download ({falha_download})" if falha_download else "portal do MPS inacessível ou sem tabelas"
        data["aviso"] = (f"{motivo}; usada a tabela local mais recente ({data.get('competencia_ref', '?')}). "
                         "Confira se há tabela mais nova no portal.")
        return data

    raise MpsIndisponivel(f"Nenhuma tabela MPS disponível: portal inacessível e nenhuma tabela em {', '.join(leitura)}.")
