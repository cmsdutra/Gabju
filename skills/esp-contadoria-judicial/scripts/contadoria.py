"""Contadoria judicial — rotinas determinísticas (skill esp-contadoria-judicial; Manual de Cálculos CJF 2026).

Executar da raiz do cofre:  .venv/Scripts/python.exe scripts/ <comando> [opções]
Opções globais (antes do comando):
  --arredondamento truncar|arredondar   padrão: truncar (critério do manual); amortização: arredondar
  --formato tabela|csv|json             padrão: tabela (markdown, números no padrão BR)
  --indices ARQ.json                    usa índices gravados (snapshot) em vez de consultar o SGS
  --salvar-indices ARQ.json             grava os índices consultados (auditoria/reprodução)
Números: aceitam 1.234,56 | 1234,56 | 1234.56 | (21.000,00). Competências: MM/AAAA.

Comandos:
  liquidacao       planilha completa por tipo de ação (4.2-fazenda | 4.2-privado | 4.3), cálculo resumido
  juros            coeficiente e percentuais (correção, juros, Selic, taxa legal) de uma competência, c/ memória mensal
  taxa-legal       taxa legal mensal (Selic − IPCA-15 | INPC), tabela do item 4.3.2
  indice           série do SGS (serie | fator-selic | apelidos)
  coeficiente      encadeia variações % informadas
  atualizar        principal × coeficiente + juros % + honorários %
  juros-simples    J = P × i × n
  juros-compostos  calcular | verificar (montante informado × simples/composto)
  price | sac      gerar | verificar tabela
  verificar-tabela consistência interna de tabela de amortização (sem presumir o sistema)
  honorarios       art. 85, §§ 3º e 5º, CPC — faixas escalonadas em salários mínimos
  selftest         reproduz os exemplos do manual (offline)
"""
import argparse
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from nucleo import Config, q, num, br, comp, comp_str, meses, emitir  # noqa: E402
import sgs as S  # noqa: E402
import liquidacao as L  # noqa: E402
import amortizacao as A  # noqa: E402
import honorarios as H  # noqa: E402


def provedor(a):
    return S.Fixo(a.indices) if a.indices else S.SGS()


def fechar(a, P):
    if a.salvar_indices and isinstance(P, S.SGS):
        P.snapshot(a.salvar_indices)
        print(f"\nÍndices usados gravados em: {a.salvar_indices}")
    if isinstance(P, S.SGS) and P.consultas and Config.formato == "tabela":
        print(f"\nFonte: Banco Central do Brasil — SGS (consulta em {P.consultas[-1][1]}); "
              f"{len(P.consultas)} requisição(ões), ex.: {P.consultas[0][0]}")


def ler_parcelas(a):
    out = []
    for p in a.parcela or []:
        k, v = p.split("=")
        out.append((comp(k), num(v)))
    if a.parcelas:
        for linha in Path(a.parcelas).read_text(encoding="utf-8-sig").splitlines()[1:]:
            if linha.strip():
                c, v = linha.split(";") if ";" in linha else linha.split(",", 1)
                out.append((comp(c), num(v)))
    if not out:
        sys.exit("informe --parcela MM/AAAA=valor (repetível) ou --parcelas arquivo.csv (competencia;valor)")
    return out


# ------------------------------------------------------------------ comandos
def c_liquidacao(a):
    P = provedor(a)
    cit, base = comp(a.citacao), comp(a.base)
    linhas, tot, avisos, mem = L.calcular(a.tipo, ler_parcelas(a), cit, base, P, a.detalhar)
    cols = list(linhas[0].keys())
    rod = {cols[0]: "Total", "Valor (A)": tot["valor"], "Principal corrigido (C)": tot["C"], "Juros total (J)": tot["J"],
           "Juros (J)": tot["J"], "Juros até 11/2021 (G)": tot["G"] or None, "Juros Selic (H)": tot["H"] or None,
           "Juros taxa legal (I)": tot["I"] or None, "Total": tot["total"]}
    rodape = [rod]
    if a.honorarios_pct is not None:
        h = q(tot["total"] * num(a.honorarios_pct) / 100)
        rodape += [{cols[0]: f"Honorários ({br(num(a.honorarios_pct))}%)", "Total": h},
                   {cols[0]: "TOTAL DA CONTA", "Total": tot["total"] + h}]
    emitir(f"Liquidação — item {a.tipo} do Manual de Cálculos CJF 2026 (cálculo resumido)", cols, linhas, rodape,
           {"Citação": a.citacao, "Data da conta": a.base, "Ajuste decimal": Config.modo})
    for av in avisos:
        print(f"\nObs.: {av}")
    if a.detalhar and Config.formato == "tabela":
        for c, m in mem.items():
            print()
            emitir(f"Memória mensal — parcela {c}", ["competencia", "correcao", "juros"], m)
    fechar(a, P)


def c_juros(a):
    P = provedor(a)
    r = L.percentuais(a.tipo, comp(a.inicio), comp(a.citacao), comp(a.base), P, detalhar=True)
    emitir(f"Percentuais — item {a.tipo}, competência {a.inicio}, data da conta {a.base}",
           ["Coeficiente", "% juros até 11/2021", "% Selic", "% taxa legal"],
           [{"Coeficiente": str(r["coef"]).replace(".", ","), "% juros até 11/2021": r["pre"], "% Selic": r["selic"], "% taxa legal": r["tl"]}])
    print()
    emitir("Memória mensal", ["competencia", "correcao", "juros"], r["memoria"])
    for av in r["avisos"]:
        print(f"\nObs.: {av}")
    fechar(a, P)


def c_taxa_legal(a):
    P = provedor(a)
    linhas = []
    for k in meses(comp(a.inicio), comp(a.fim)):
        d = (k[0], k[1] - 1) if k[1] > 1 else (k[0] - 1, 12)
        tl = P.taxa_legal(k, a.indice)
        linhas.append({"Competência": comp_str(k), "Aplicação": comp_str((k[0] + (k[1] == 12), k[1] % 12 + 1)),
                       "Dados de": comp_str(d), "Fator Selic": str(P.fator_selic(d)).replace(".", ","),
                       f"% {a.indice.upper()}": P.mensal(a.indice, d), "Taxa legal % a.m.": str(tl).replace(".", ",")})
    emitir(f"Taxa legal (Selic − {a.indice.upper()}), piso zero", list(linhas[0].keys()), linhas)
    fechar(a, P)


def c_indice(a):
    if a.sub == "apelidos":
        emitir("Apelidos → série SGS", ["apelido", "codigo", "descricao"],
               [{"apelido": k, "codigo": c, "descricao": d} for k, (c, d) in S.SERIES.items()])
        return
    P = S.SGS()
    if a.sub == "fator-selic":
        k = comp(a.competencia)
        f = P.fator_selic(k)
        emitir(f"Fator mensal Selic {a.competencia} (produto das taxas diárias)", ["Fator", "Taxa % a.m."],
               [{"Fator": str(f).replace(".", ","), "Taxa % a.m.": str(q((f - 1) * 100, 6, "arredondar")).replace(".", ",")}])
    else:
        cod = S.codigo(a.indice)
        dados = P.bruto(cod, comp(a.inicio), comp(a.fim))
        if not dados:
            sys.exit("Sem dados no período (não divulgado ou período inválido).")
        if "dataFim" in dados[0]:
            emitir(f"Série SGS {cod}", ["data", "dataFim", "valor"], dados)
        else:
            coef = Decimal(1)
            linhas = []
            for d in dados:
                v = Decimal(d["valor"]); coef *= 1 + v / 100
                linhas.append({"competencia": d["data"][3:], "valor %": d["valor"].replace(".", ",")})
            rod = [{"competencia": "Coeficiente acumulado", "valor %": str(q(coef, 10)).replace(".", ",")}] if a.acumular else None
            emitir(f"Série SGS {cod} ({S.SERIES.get(a.indice, ('', ''))[1] or a.indice})", ["competencia", "valor %"], linhas, rod)
    fechar(a, P)


def c_coeficiente(a):
    coef = Decimal(1)
    for v in a.variacoes:
        coef *= 1 + num(v) / 100
    emitir("Coeficiente acumulado", ["Variações", "Coeficiente"], [{"Variações": len(a.variacoes), "Coeficiente": str(q(coef, 10)).replace(".", ",")}])


def c_atualizar(a):
    P_, c = num(a.principal), num(a.coeficiente)
    C = q(P_ * c)
    J = q(C * num(a.juros_pct) / 100) if a.juros_pct else Decimal(0)
    l = [{"Principal": P_, "Coeficiente": str(c).replace(".", ","), "Principal corrigido": C, "Juros": J, "Total": C + J}]
    if a.honorarios_pct:
        h = q((C + J) * num(a.honorarios_pct) / 100)
        l[0].update({"Honorários": h, "Total geral": C + J + h})
    emitir("Atualização", list(l[0].keys()), l)


def c_juros_simples(a):
    p, i, n = num(a.principal), num(a.taxa_mensal_pct) / 100, num(a.meses)
    j = q(p * i * n)
    emitir("Juros simples", ["Principal", "Taxa % a.m.", "Meses", "Juros", "Total"],
           [{"Principal": p, "Taxa % a.m.": num(a.taxa_mensal_pct), "Meses": str(n), "Juros": j, "Total": p + j}])


def c_juros_compostos(a):
    p, i, n = num(a.principal), num(a.taxa_mensal_pct) / 100, num(a.meses)
    comp_ = q(p * (1 + i) ** n)
    if a.sub == "calcular":
        emitir("Juros compostos", ["Principal", "Montante", "Juros"], [{"Principal": p, "Montante": comp_, "Juros": comp_ - p}])
        return
    simp, inf, tol = q(p * (1 + i * n)), num(a.montante_informado), num(a.tolerancia)
    emitir("Montante informado × regimes", ["Informado", "Esperado simples", "Dif. simples", "Esperado composto", "Dif. composto"],
           [{"Informado": inf, "Esperado simples": simp, "Dif. simples": abs(inf - simp), "Esperado composto": comp_, "Dif. composto": abs(inf - comp_)}])
    cs, cc = abs(inf - simp) <= tol, abs(inf - comp_) <= tol
    print("\n" + ("Compatível apenas com capitalização SIMPLES." if cs and not cc else
                  "Compatível apenas com capitalização COMPOSTA." if cc and not cs else
                  "Compatível com ambos os regimes dentro da tolerância." if cs else
                  "INCOMPATÍVEL com ambos os regimes — confira transcrição de taxa, prazo e montante antes de concluir."))


def c_amort(a, func, rotulo):
    p, i, n = num(a.principal), num(a.taxa_mensal_pct) / 100, int(a.parcelas)
    ref, linhas = func(p, i, n)
    if a.sub == "gerar":
        emitir(f"Tabela {rotulo} ({'prestação' if rotulo == 'Price' else 'amortização'} {br(ref)})", list(A.CAMPOS[:0]) + ["periodo", *A.CAMPOS], linhas)
        return
    achados = A.comparar(linhas, A.ler_tabela(a.tabela), num(a.tolerancia), rotulo)
    print("\n".join(achados) if achados else f"Nenhuma divergência acima da tolerância — tabela regular para {rotulo}.")


def c_verificar_tabela(a):
    achados = A.verificar_interna(A.ler_tabela(a.tabela), num(a.tolerancia),
                                  num(a.principal) if a.principal else None,
                                  num(a.taxa_mensal_pct) / 100 if a.taxa_mensal_pct else None)
    print("\n".join(achados) if achados else "Nenhuma irregularidade acima da tolerância.")


def c_honorarios(a):
    base = num(a.base)
    if a.salario_minimo:
        sm = num(a.salario_minimo)
    else:
        P = S.SGS(); sm = P.mensal("salario-minimo", comp(a.data_sm))
    pcts = [num(x) for x in a.percentuais.split(";")]
    linhas, total = H.escalonar(base, sm, pcts)
    emitir(f"Honorários — art. 85, §§ 3º e 5º, CPC (salário mínimo R$ {br(sm)})", ["Faixa", "Base na faixa", "%", "Honorários"],
           linhas, [{"Faixa": "Total", "Honorários": total}])


def c_selftest(a):
    import selftest
    sys.exit(selftest.main())


# ------------------------------------------------------------------ CLI
def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--arredondamento", choices=("truncar", "arredondar"))
    p.add_argument("--formato", choices=("tabela", "csv", "json"), default="tabela")
    p.add_argument("--indices", help="JSON de índices gravados (snapshot)")
    p.add_argument("--salvar-indices", help="grava os índices consultados neste JSON")
    sp = p.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("liquidacao", help="planilha completa por tipo de ação")
    s.add_argument("--tipo", required=True, choices=L.TIPOS)
    s.add_argument("--parcela", action="append", help="MM/AAAA=valor (repetível)")
    s.add_argument("--parcelas", help="CSV competencia;valor (com cabeçalho)")
    s.add_argument("--citacao", required=True, help="MM/AAAA (termo inicial dos juros)")
    s.add_argument("--base", required=True, help="MM/AAAA (data da conta)")
    s.add_argument("--honorarios-pct")
    s.add_argument("--detalhar", action="store_true", help="memória mensal por parcela")
    s.set_defaults(fn=c_liquidacao)

    s = sp.add_parser("juros", help="percentuais e memória mensal de uma competência")
    s.add_argument("--tipo", required=True, choices=L.TIPOS)
    s.add_argument("--inicio", required=True, help="competência da parcela MM/AAAA")
    s.add_argument("--citacao", required=True)
    s.add_argument("--base", required=True)
    s.set_defaults(fn=c_juros)

    s = sp.add_parser("taxa-legal", help="taxa legal mensal (Selic − índice)")
    s.add_argument("--indice", choices=("ipca15", "inpc"), default="ipca15")
    s.add_argument("--inicio", required=True)
    s.add_argument("--fim", required=True)
    s.set_defaults(fn=c_taxa_legal)

    s = sp.add_parser("indice", help="consulta ao SGS")
    ss = s.add_subparsers(dest="sub", required=True)
    x = ss.add_parser("serie"); x.add_argument("--indice", required=True); x.add_argument("--inicio", required=True)
    x.add_argument("--fim", required=True); x.add_argument("--acumular", action="store_true")
    x = ss.add_parser("fator-selic"); x.add_argument("--competencia", required=True)
    ss.add_parser("apelidos")
    s.set_defaults(fn=c_indice)

    s = sp.add_parser("coeficiente"); s.add_argument("variacoes", nargs="+"); s.set_defaults(fn=c_coeficiente)
    s = sp.add_parser("atualizar"); s.add_argument("--principal", required=True); s.add_argument("--coeficiente", required=True)
    s.add_argument("--juros-pct"); s.add_argument("--honorarios-pct"); s.set_defaults(fn=c_atualizar)
    s = sp.add_parser("juros-simples"); s.add_argument("--principal", required=True); s.add_argument("--taxa-mensal-pct", required=True)
    s.add_argument("--meses", required=True); s.set_defaults(fn=c_juros_simples)

    s = sp.add_parser("juros-compostos"); ss = s.add_subparsers(dest="sub", required=True)
    for nome in ("calcular", "verificar"):
        x = ss.add_parser(nome); x.add_argument("--principal", required=True); x.add_argument("--taxa-mensal-pct", required=True)
        x.add_argument("--meses", required=True)
        if nome == "verificar":
            x.add_argument("--montante-informado", required=True); x.add_argument("--tolerancia", default="0.01")
    s.set_defaults(fn=c_juros_compostos)

    for nome, func, rot in (("price", A.price, "Price"), ("sac", A.sac, "SAC")):
        s = sp.add_parser(nome); ss = s.add_subparsers(dest="sub", required=True)
        for sub in ("gerar", "verificar"):
            x = ss.add_parser(sub); x.add_argument("--principal", required=True); x.add_argument("--taxa-mensal-pct", required=True)
            x.add_argument("--parcelas", required=True)
            if sub == "verificar":
                x.add_argument("--tabela", required=True); x.add_argument("--tolerancia", default="0.05")
        s.set_defaults(fn=lambda a, f=func, r=rot: c_amort(a, f, r), amortizacao=True)

    s = sp.add_parser("verificar-tabela"); s.add_argument("--tabela", required=True); s.add_argument("--principal")
    s.add_argument("--taxa-mensal-pct"); s.add_argument("--tolerancia", default="0.05")
    s.set_defaults(fn=c_verificar_tabela, amortizacao=True)

    s = sp.add_parser("honorarios"); s.add_argument("--base", required=True, help="valor da condenação/proveito")
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--salario-minimo"); g.add_argument("--data-sm", help="MM/AAAA — busca o SM vigente no SGS (série 1619)")
    s.add_argument("--percentuais", required=True, help="5 percentuais 'I;II;III;IV;V', ex.: 10;8;5;3;1")
    s.set_defaults(fn=c_honorarios)

    s = sp.add_parser("selftest"); s.set_defaults(fn=c_selftest)

    a = p.parse_args()
    Config.formato = a.formato
    Config.modo = a.arredondamento or ("arredondar" if getattr(a, "amortizacao", False) else "truncar")
    try:
        a.fn(a)
    except (S.ErroIndice, L.ErroRegra, ValueError) as e:
        sys.exit(f"ERRO: {e}")


if __name__ == "__main__":
    main()
