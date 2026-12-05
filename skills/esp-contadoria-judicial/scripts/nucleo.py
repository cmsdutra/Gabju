"""Núcleo comum: números (Decimal), arredondamento/truncamento, competências e saída."""
import csv
import io
import json
import re
from decimal import Decimal, ROUND_DOWN, ROUND_HALF_UP, getcontext

getcontext().prec = 40

MODOS = {"truncar": ROUND_DOWN, "arredondar": ROUND_HALF_UP}


class Config:
    """Configuração global de execução (definida pela CLI)."""
    modo = "truncar"      # manual CJF: truncamento das casas decimais em cada etapa
    formato = "tabela"    # tabela | csv | json


def q(valor, casas=2, modo=None):
    """Ajusta `valor` a `casas` decimais pelo modo vigente (truncar|arredondar)."""
    return Decimal(valor).quantize(Decimal(1).scaleb(-casas), rounding=MODOS[modo or Config.modo])


def num(texto):
    """Converte texto em Decimal. Aceita '1.234,56' (BR), '1234,56', '1234.56', 'R$ 1.234,56', '(21.000,00)'.

    Com vírgula → vírgula é o separador decimal e pontos são milhares.
    Sem vírgula → ponto é o separador decimal.
    """
    if isinstance(texto, Decimal):
        return texto
    s = str(texto).strip().replace("R$", "").replace(" ", "").replace(" ", "")
    negativo = s.startswith("(") and s.endswith(")")
    s = s.strip("()")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    if not re.fullmatch(r"[+-]?\d+(\.\d+)?", s):
        raise ValueError(f"número inválido: {texto!r}")
    v = Decimal(s)
    return -v if negativo else v


def br(valor, casas=2):
    """Formata Decimal no padrão brasileiro: 1.234,56 (negativo entre parênteses, como no manual)."""
    if valor is None:
        return "-"
    v = Decimal(valor)
    s = f"{abs(v):,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"({s})" if v < 0 else s


# ---------------------------------------------------------------- competências
def comp(texto):
    """'MM/AAAA' → (ano, mês)."""
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{4})\s*", str(texto))
    if not m or not 1 <= int(m.group(1)) <= 12:
        raise ValueError(f"competência inválida (use MM/AAAA): {texto!r}")
    return int(m.group(2)), int(m.group(1))


def comp_str(k):
    return f"{k[1]:02d}/{k[0]}"


def soma_mes(k, n):
    a, m = k
    t = a * 12 + (m - 1) + n
    return t // 12, t % 12 + 1


def meses(ini, fim):
    """Lista de competências de ini a fim (inclusive)."""
    out, k = [], ini
    while k <= fim:
        out.append(k)
        k = soma_mes(k, 1)
    return out


# ---------------------------------------------------------------- saída
def emitir(titulo, colunas, linhas, rodape=None, meta=None):
    """Imprime linhas (lista de dicts com valores já formatados ou Decimal) no formato vigente."""
    if Config.formato == "json":
        def conv(v):
            return str(v) if isinstance(v, Decimal) else v
        print(json.dumps({"titulo": titulo, "meta": meta or {}, "linhas": [{c: conv(l.get(c)) for c in colunas} for l in linhas],
                          "rodape": [{c: conv(l.get(c)) for c in colunas} for l in (rodape or [])]}, ensure_ascii=False, indent=1))
        return
    if Config.formato == "csv":
        buf = io.StringIO()
        w = csv.writer(buf, delimiter=";", lineterminator="\n")
        w.writerow(colunas)
        for l in list(linhas) + list(rodape or []):
            w.writerow([_cel(l.get(c)) for c in colunas])
        print(buf.getvalue(), end="")
        return
    if titulo:
        print(f"**{titulo}**\n")
    for k, v in (meta or {}).items():
        print(f"- {k}: {v}")
    if meta:
        print()
    print("| " + " | ".join(colunas) + " |")
    print("|" + "|".join("---" for _ in colunas) + "|")
    for l in linhas:
        print("| " + " | ".join(_cel(l.get(c)) for c in colunas) + " |")
    for l in rodape or []:
        print("| " + " | ".join(f"**{_cel(l.get(c))}**" if _cel(l.get(c)) not in ("", "-") else _cel(l.get(c)) for c in colunas) + " |")


def _cel(v):
    if v is None:
        return ""
    if isinstance(v, Decimal):
        return br(v)
    return str(v)
