"""Índices oficiais: API pública do Banco Central (SGS) + grandezas derivadas usadas pelo manual CJF.

Provedor `SGS` consulta a API (em blocos anuais — limite de 10 anos p/ séries diárias e falhas
em janelas longas p/ séries por aniversário) e registra cada valor usado (auditoria).
Provedor `Fixo` serve valores gravados em JSON (snapshot de tarefa ou fixture de teste).
"""
import json
import urllib.error
import urllib.request
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from nucleo import comp_str, q, soma_mes

SERIES = {
    "selic": (4390, "Selic acumulada no mês (% a.m.)"),
    "selic-diaria": (11, "Selic diária (% a.d.)"),
    "ipca": (433, "IPCA — IBGE (% a.m.)"),
    "ipca15": (7478, "IPCA-15 — IBGE (% a.m.)"),
    "ipcae": (10764, "IPCA-E — IBGE (% a.m.)"),
    "inpc": (188, "INPC — IBGE (% a.m.)"),
    "igpm": (189, "IGP-M — FGV (% a.m.)"),
    "igpdi": (190, "IGP-DI — FGV (% a.m.)"),
    "tr": (226, "TR (% no período de aniversário)"),
    "poupanca": (195, "Poupança — rendimento (% no período de aniversário)"),
    "salario-minimo": (1619, "Salário mínimo (R$)"),
}
URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{c}/dados?formato=json&dataInicial={i}&dataFinal={f}"


class ErroIndice(Exception):
    pass


def codigo(apelido):
    if str(apelido).isdigit():
        return int(apelido)
    if apelido not in SERIES:
        raise ErroIndice(f"apelido desconhecido: {apelido}")
    return SERIES[apelido][0]


class Base:
    """Grandezas derivadas comuns aos provedores."""

    def __init__(self):
        self.usados = {}

    def _reg(self, chave, valor):
        self.usados[chave] = str(valor)
        return valor

    def fator_selic(self, k):
        """Fator mensal da Selic, 8 casas: produto das taxas diárias (série 11) do mês k."""
        raise NotImplementedError

    def juros_poupanca(self, k):
        """Juros da poupança (% no mês k, sem a TR): (1+rend)/(1+TR) − 1, aniversário dia 1."""
        raise NotImplementedError

    def taxa_legal(self, k, indice):
        """Taxa legal da competência k (Lei n. 14.905/2024; Res. CMN n. 5.171/2024): Selic e índice do mês k−1;
        fator Selic ÷ (1 + índice) − 1, piso zero, 6 casas truncadas (tabela do item 4.3.2 do manual)."""
        d = soma_mes(k, -1)
        t = (self.fator_selic(d) / (1 + self.mensal(indice, d) / 100) - 1) * 100
        return self._reg(f"taxa-legal-{indice}:{comp_str(k)}", max(Decimal(0), q(t, 6, "truncar")))


class SGS(Base):
    def __init__(self):
        super().__init__()
        self._ano = {}       # (codigo, ano) -> lista bruta
        self.consultas = []  # (url, data/hora)

    def _bloco(self, cod, ano):
        chave = (cod, ano)
        if chave not in self._ano:
            url = URL.format(c=cod, i=f"01/01/{ano}", f=f"31/12/{ano}")
            req = urllib.request.Request(url, headers={"User-Agent": "contadoria-sgs/2.0", "Accept": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    corpo = r.read().decode("utf-8")
                dados = json.loads(corpo) if corpo.lstrip().startswith("[") else []
            except urllib.error.HTTPError as e:
                dados = [] if e.code == 404 else None
                if dados is None:
                    raise ErroIndice(f"falha HTTP {e.code} em {url}")
            except Exception as e:
                raise ErroIndice(f"falha na consulta {url}: {e}")
            self._ano[chave] = dados
            self.consultas.append((url, datetime.now().strftime("%d/%m/%Y %H:%M")))
        return self._ano[chave]

    def bruto(self, cod, ini, fim):
        """Registros brutos da série entre competências ini e fim."""
        out = []
        for ano in range(ini[0], fim[0] + 1):
            for d in self._bloco(cod, ano):
                k = (int(d["data"][6:10]), int(d["data"][3:5]))
                if ini <= k <= fim:
                    out.append(d)
        return out

    def mensal(self, indice, k):
        cod = codigo(indice)
        for d in self._bloco(cod, k[0]):
            if d["data"] == f"01/{k[1]:02d}/{k[0]}":
                return self._reg(f"{indice}:{comp_str(k)}", Decimal(d["valor"]))
        raise ErroIndice(f"{indice} sem valor para {comp_str(k)} (não divulgado ou fora da série)")

    def fator_selic(self, k):
        dias = [d for d in self._bloco(11, k[0]) if d["data"][3:5] == f"{k[1]:02d}"]
        if not dias:
            raise ErroIndice(f"Selic diária sem dados para {comp_str(k)}")
        f = Decimal(1)
        for d in dias:
            f *= 1 + Decimal(d["valor"]) / 100
        return self._reg(f"fator-selic:{comp_str(k)}", q(f, 8, "arredondar"))

    def juros_poupanca(self, k):
        dia = f"01/{k[1]:02d}/{k[0]}"
        p = next((d for d in self._bloco(195, k[0]) if d["data"] == dia), None)
        t = next((d for d in self._bloco(226, k[0]) if d["data"] == dia), None)
        if p is None or t is None:
            raise ErroIndice(f"poupança/TR sem dados para {comp_str(k)}")
        j = ((1 + Decimal(p["valor"]) / 100) / (1 + Decimal(t["valor"]) / 100) - 1) * 100
        return self._reg(f"juros-poupanca:{comp_str(k)}", j)

    def snapshot(self, caminho):
        """Grava os valores usados + consultas (auditoria / reprodução offline via `Fixo`)."""
        Path(caminho).parent.mkdir(parents=True, exist_ok=True)
        Path(caminho).write_text(json.dumps({"fonte": "Banco Central do Brasil — SGS",
                                             "consultas": [{"url": u, "data": d} for u, d in self.consultas],
                                             "valores": self.usados}, ensure_ascii=False, indent=1), encoding="utf-8")


class Fixo(Base):
    """Valores gravados: {"valores": {"ipcae:01/2020": "0.71", "fator-selic:08/2025": "1.01164156", ...}}."""

    def __init__(self, caminho):
        super().__init__()
        self.v = {k: Decimal(x) for k, x in json.loads(Path(caminho).read_text(encoding="utf-8"))["valores"].items()}

    def _get(self, chave):
        if chave not in self.v:
            raise ErroIndice(f"valor ausente no arquivo de índices: {chave}")
        return self._reg(chave, self.v[chave])

    def mensal(self, indice, k):
        return self._get(f"{indice}:{comp_str(k)}")

    def fator_selic(self, k):
        return self._get(f"fator-selic:{comp_str(k)}")

    def juros_poupanca(self, k):
        return self._get(f"juros-poupanca:{comp_str(k)}")
