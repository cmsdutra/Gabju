"""Normalização de nomes de medicamentos, sais farmacêuticos, CID-10 e busca aproximada."""

from __future__ import annotations

import difflib
import re
import unicodedata

# Sais, ésteres e prefixos farmacêuticos comuns na DCB/Anvisa/RENAME.
PREFIXOS_SAIS = (
    "cloridrato de",
    "dicloridrato de",
    "monocloridrato de",
    "hemifumarato de",
    "fumarato de",
    "maleato de",
    "mesilato de",
    "besilato de",
    "tosilato de",
    "tartarato de",
    "hemitartarato de",
    "bitartarato de",
    "succinato de",
    "fosfato de",
    "fosfato dissodico de",
    "fosfato sodico de",
    "sulfato de",
    "acetato de",
    "propionato de",
    "valerato de",
    "dipropionato de",
    "benzoato de",
    "citrato de",
    "oxalato de",
    "bromidrato de",
    "brometo de",
    "cloreto de",
    "nitrato de",
    "lactato de",
    "gluconato de",
    "palmitato de",
    "estearato de",
    "pamoato de",
    "malato de",
    "aspartato de",
    "iodeto de",
    "salicilato de",
    "sodio",
    "potassio",
    "calcio",
)

SUFIXOS_SAIS = (
    "sodico",
    "sodica",
    "dissodico",
    "dissodica",
    "potassico",
    "potassica",
    "calcico",
    "calcica",
    "monoidratado",
    "monohidratado",
    "diidratado",
    "di-hidratado",
    "triidratado",
    "anidro",
    "micronizado",
    "pegilado",
    "recombinante",
)

_RE_ESPACOS = re.compile(r"\s+")
_RE_PONTUACAO = re.compile(r"[^\w\s+.-]", re.UNICODE)
_RE_CID = re.compile(r"^([A-Z]\d{2})(?:\.?(\d))?")
_RE_CARACTERES_ARQUIVO = re.compile(r'[\\/:*?"<>|]+')


def remover_acentos(texto: str) -> str:
    """Remove diacríticos mantendo caracteres ASCII legíveis."""
    nfkd = unicodedata.normalize("NFKD", texto or "")
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def normalizar_texto(texto: str) -> str:
    """Converte para minúsculas sem acentos e espaços colapsados."""
    limpo = remover_acentos(texto).lower()
    limpo = _RE_PONTUACAO.sub(" ", limpo)
    return _RE_ESPACOS.sub(" ", limpo).strip()


def normalizar_medicamento(nome: str) -> str:
    """Normaliza nome de medicamento removendo acentos, dosagens soltas e sais comuns.

    Exemplos:
        "Cloridrato de Metformina 850 mg" -> "metformina"
        "Hemifumarato de Quetiapina" -> "quetiapina"
        "Omeprazol sódico" -> "omeprazol"
    """
    base = normalizar_texto(nome)
    # Remove concentrações comuns (ex.: 500 mg, 10 mg/ml, 100 mcg, 20 ui)
    base = re.sub(r"\b\d+(?:[.,]\d+)?\s*(?:mg|mcg|ug|g|ml|l|ui|u|%)(?:/\w+)?\b", " ", base)
    base = _RE_ESPACOS.sub(" ", base).strip()

    # Remove prefixos de sais (pode haver mais de um ou combinação simples)
    alterou = True
    while alterou:
        alterou = False
        for pref in PREFIXOS_SAIS:
            if base.startswith(pref + " "):
                base = base[len(pref) + 1 :].strip()
                alterou = True
                break

    # Remove sufixos de sais ao final
    palavras = base.split()
    while len(palavras) > 1 and palavras[-1] in SUFIXOS_SAIS:
        palavras.pop()

    return " ".join(palavras).strip()


def normalizar_cid(cid: str | None) -> str | None:
    """Padroniza código CID-10 (ex.: 'g111' -> 'G11.1', 'M45' -> 'M45')."""
    if not cid or not cid.strip():
        return None
    limpo = remover_acentos(cid).upper().strip()
    m = _RE_CID.match(limpo)
    if not m:
        return limpo
    raiz_cid, sub = m.group(1), m.group(2)
    return f"{raiz_cid}.{sub}" if sub else raiz_cid


def cid_categoria(cid: str | None) -> str | None:
    """Retorna a categoria de 3 caracteres do CID-10 (ex.: 'G11.1' -> 'G11')."""
    norm = normalizar_cid(cid)
    if not norm:
        return None
    return norm.split(".")[0]


def corresponde_medicamento(consulta: str, candidato: str, limiar_aproximado: float = 0.84) -> tuple[bool, float, str]:
    """Avalia se `candidato` corresponde à `consulta` farmacológica.

    Retorna `(casou, pontuacao, tipo_correspondencia)` onde `tipo_correspondencia`
    é `'exata'`, `'contem'`, `'aproximada'` ou `'nenhuma'`.
    """
    q_raw = normalizar_texto(consulta)
    q_norm = normalizar_medicamento(consulta)
    c_raw = normalizar_texto(candidato)
    c_norm = normalizar_medicamento(candidato)

    if not q_norm or not c_norm:
        return False, 0.0, "nenhuma"

    # 1. Igualdade exata (com ou sem sal)
    if q_norm == c_norm or q_raw == c_raw:
        return True, 1.0, "exata"

    # 2. Contido como termo inteiro em lista de princípios ativos (separados por vírgula, +, ;)
    partes = [normalizar_medicamento(p) for p in re.split(r"[,;+/]", candidato) if p.strip()]
    for parte in partes:
        if parte == q_norm:
            return True, 0.98, "exata"

    # 3. Substring com fronteira de palavra (ex.: "adalimumabe" em "adalimumabe 40 mg")
    if len(q_norm) >= 4 and re.search(rf"\b{re.escape(q_norm)}\b", c_norm):
        return True, 0.92, "contem"

    # 4. Similaridade aproximada (erros de grafia, hifenização, sufixos)
    melhor = difflib.SequenceMatcher(None, q_norm, c_norm).ratio()
    for parte in partes:
        if parte:
            melhor = max(melhor, difflib.SequenceMatcher(None, q_norm, parte).ratio())
    if melhor >= limiar_aproximado:
        return True, round(melhor, 3), "aproximada"

    return False, round(melhor, 3), "nenhuma"


def sanitizar_nome_arquivo(texto: str) -> str:
    """Remove caracteres proibidos em nomes de arquivo (Windows/Linux) e colapsa espaços."""
    limpo = _RE_CARACTERES_ARQUIVO.sub(" ", texto or "")
    limpo = _RE_ESPACOS.sub(" ", limpo).strip(" .")
    return limpo


def formatar_titulo_medicamento(nome: str) -> str:
    """Formata o nome do medicamento de forma limpa para título e nome de arquivo."""
    limpo = sanitizar_nome_arquivo(nome)
    if not limpo:
        return "Medicamento"
    # Preserva siglas em maiúsculas se já vierem assim; se tudo minúsculo/maiúsculo, capitaliza primeira letra
    if limpo.islower() or limpo.isupper():
        return limpo[0].upper() + limpo[1:].lower()
    return limpo
