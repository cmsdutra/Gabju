"""Geração do Relatório Técnico Preliminar (Temas 6 e 1.234/STF) e salvamento padronizado.

Padrão de salvamento na biblioteca (`referências locais Pronta/Direito Sanitário/`):
- Com CID: `Triagem - <Medicamento> (<CID>).md`
- Sem CID: `Triagem - <Medicamento>.md`

Integra dados determinísticos (Anvisa com protocolo/processo, CMED/PMVG, Conitec/RENAME/PCDT
e e-NatJus) com bloco estruturado de complementação técnico-científica pelo agente
(skill `esp-direito-sanitario`), preservando esse bloco entre reexecuções do motor.
"""

from __future__ import annotations

import datetime as dt
import re
from pathlib import Path
from typing import Any

from saude.config import pasta_pesquisa
from saude.normalizacao import (
    formatar_titulo_medicamento,
    normalizar_cid,
    sanitizar_nome_arquivo,
)

_RE_CREATED = re.compile(r"^created:\s*(\d{4}-\d{2}-\d{2})\s*$", re.MULTILINE)
MARCADOR_AGENTE_INICIO = "<!-- agente:complemento:inicio -->"
MARCADOR_AGENTE_FIM = "<!-- agente:complemento:fim -->"
_RE_BLOCO_AGENTE = re.compile(
    rf"{re.escape(MARCADOR_AGENTE_INICIO)}(.*?){re.escape(MARCADOR_AGENTE_FIM)}",
    re.DOTALL,
)


def _escapar_celula(texto: Any, limite: int = 160) -> str:
    """Limpa quebras de linha e pipes para célula de tabela Markdown."""
    s = " ".join(str(texto or "—").replace("|", "\\|").split())
    if len(s) > limite:
        return s[: limite - 1].rstrip() + "…"
    return s or "—"


def _formatar_timestamp(ts: float | None) -> str:
    """Converte epoch Unix para data/hora local legível."""
    if not ts:
        return "—"
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _formatar_reais(valor: float | None) -> str:
    """Formata float em moeda brasileira ('R$ 12.345,67') ou '—'."""
    if valor is None:
        return "—"
    inteiro, frac = f"{valor:,.2f}".split(".")
    return f"R$ {inteiro.replace(',', '.')},{frac}"


def nome_arquivo_padrao(
    medicamento: str,
    cid: str | None,
    config: dict[str, Any],
) -> tuple[str, str]:
    """Monta `(titulo, nome_arquivo_md)` padronizado respeitando limite de caminho do Windows."""
    cfg_saida = config["saida"]
    prefixo = sanitizar_nome_arquivo(cfg_saida.get("prefixo_arquivo", "Triagem")) or "Triagem"
    pasta_rel = str(cfg_saida["pasta_pesquisa"]).rstrip("/\\")
    limite_rel = int(cfg_saida.get("limite_caminho_relativo", 209))

    med_limpo = formatar_titulo_medicamento(medicamento)
    cid_norm = normalizar_cid(cid)
    sufixo_cid = f" ({sanitizar_nome_arquivo(cid_norm)})" if cid_norm else ""

    overhead = len(pasta_rel) + 1 + len(prefixo) + 3 + len(sufixo_cid) + 3
    max_med = max(16, limite_rel - overhead)
    if len(med_limpo) > max_med:
        med_limpo = med_limpo[:max_med].rstrip(" -.,;")

    titulo = f"{prefixo} - {med_limpo}{sufixo_cid}"
    return titulo, f"{titulo}.md"


def caminho_relatorio_padrao(
    medicamento: str,
    cid: str | None,
    config: dict[str, Any],
    raiz: Path | None = None,
) -> tuple[str, Path]:
    """Retorna `(titulo, caminho_absoluto)` para salvamento na pasta de Pesquisa Pronta."""
    titulo, nome_arq = nome_arquivo_padrao(medicamento, cid, config)
    pasta = pasta_pesquisa(config, raiz)
    return titulo, pasta / nome_arq


def _resumo_tendencia_enatjus(enatjus: dict[str, Any]) -> str:
    """Produz frase objetiva da tendência das NTs do e-NatJus."""
    if not enatjus.get("ok"):
        return "Indisponível (falha na consulta ao e-NatJus)"
    total = int(enatjus.get("total_geral") or 0)
    if total == 0:
        return "Sem Notas Técnicas localizadas para o recorte"

    rec_tot = int(enatjus.get("recentes_total") or 0)
    rec_fav = enatjus.get("recentes_favoraveis")
    rec_desf = enatjus.get("recentes_desfavoraveis")
    tot_fav = enatjus.get("total_favoraveis")
    tot_desf = enatjus.get("total_desfavoraveis")

    if rec_fav is not None and rec_desf is not None and rec_tot > 0:
        if rec_desf > rec_fav:
            tend = f"{rec_desf} de {rec_tot} recentes não favoráveis"
        elif rec_fav > rec_desf:
            tend = f"{rec_fav} de {rec_tot} recentes favoráveis"
        else:
            tend = f"equilíbrio ({rec_fav} favoráveis × {rec_desf} não favoráveis nas {rec_tot} recentes)"
        return f"{total} no total ({tot_fav} favoráveis, {tot_desf} não favoráveis); {tend}"

    return f"{total} localizadas (conclusão não detalhada por limite de resposta do servidor)"


def _montar_checklist(resultado: dict[str, Any]) -> list[tuple[str, str, str]]:
    """Cruza os dados das 4 fontes determinísticas nos parâmetros dos Temas 6 e 1.234 do STF."""
    anvisa = resultado["anvisa"]
    cmed = resultado.get("cmed") or {"ok": False, "erro": "Não consultado"}
    conitec = resultado["conitec"]
    enatjus = resultado["enatjus"]
    cid = resultado["consulta"].get("cid")

    linhas: list[tuple[str, str, str]] = []

    # 1. Registro na Anvisa (incluindo processo/protocolo principal)
    if not anvisa.get("ok"):
        linhas.append(("Registro na Anvisa", "⚠️ Indisponível", anvisa.get("erro") or "Falha de consulta"))
    elif anvisa.get("ativos", 0) > 0:
        pa = anvisa.get("principio_ativo_padronizado") or "—"
        reg_princ = (anvisa.get("registros") or [{}])[0]
        proc = reg_princ.get("numero_processo") or ""
        det_proc = f"; proc. Anvisa principal: {proc}" if proc else ""
        linhas.append(
            (
                "Registro na Anvisa",
                "✅ Válido",
                f"{anvisa['ativos']} registro(s) válido(s), {anvisa['inativos']} inativo(s); DCB: {pa}{det_proc}",
            )
        )
    elif anvisa.get("inativos", 0) > 0:
        linhas.append(
            (
                "Registro na Anvisa",
                "⚠️ Apenas inativo/caduco",
                f"0 válidos e {anvisa['inativos']} inativo(s)/caduco(s) — verificar Tema 500/STF",
            )
        )
    else:
        linhas.append(
            (
                "Registro na Anvisa",
                "❌ Não localizado",
                "Sem correspondência na base aberta — conferir grafia/DCB e regime do Tema 500/1.161",
            )
        )

    # 2. Preço CMED / PMVG
    if not cmed.get("ok"):
        linhas.append(("Preço regulado (CMED/PMVG)", "⚠️ Indisponível", cmed.get("erro") or "Falha de consulta"))
    elif cmed.get("apresentacoes"):
        menor0 = _formatar_reais(cmed.get("menor_pmvg_0"))
        menor18 = _formatar_reais(cmed.get("menor_pmvg_18"))
        menor20 = _formatar_reais(cmed.get("menor_pmvg_20"))
        cap = cmed.get("cap_percentual", 21.53)
        linhas.append(
            (
                "Preço regulado (CMED/PMVG)",
                f"💰 {len(cmed['apresentacoes'])} apres.",
                f"Menor PMVG (CAP {cap:.2f}%): 0% {menor0} · 18% {menor18} · 20% {menor20} (custo anual depende da posologia)",
            )
        )
    else:
        linhas.append(
            (
                "Preço regulado (CMED/PMVG)",
                "— Sem registro CMED",
                "Nenhuma apresentação localizada na tabela aberta CMED — conferir lista oficial",
            )
        )

    # 3. Incorporação ao SUS / RENAME e Componente
    if not conitec.get("ok"):
        linhas.append(("Incorporação ao SUS / RENAME", "⚠️ Indisponível", conitec.get("erro") or "Falha de consulta"))
    else:
        ren = conitec.get("rename") or []
        if ren:
            comps = sorted({r.get("componente", "") for r in ren if r.get("componente")})
            grupos = sorted({f"Grupo {r['grupo_ceaf']}" for r in ren if r.get("grupo_ceaf")})
            det = ", ".join(comps)
            if grupos:
                det += f" ({', '.join(grupos)})"
            linhas.append(("Incorporação ao SUS / RENAME", "✅ Na RENAME 2024", det))
        elif conitec.get("tem_incorporacao"):
            linhas.append(
                (
                    "Incorporação ao SUS / RENAME",
                    "⚠️ Incorporado na Conitec (ausente na RENAME 2024)",
                    "Conferir efetiva disponibilização e portaria de incorporação",
                )
            )
        else:
            linhas.append(
                (
                    "Incorporação ao SUS / RENAME",
                    "❌ Não incorporado",
                    "Ausente na RENAME 2024 e sem incorporação registrada na Conitec — aplicar Temas 6 e 1.234",
                )
            )

    # 4. PCDT para o CID
    if not conitec.get("ok"):
        linhas.append(("PCDT / Protocolo Clínico", "⚠️ Indisponível", "Base Conitec indisponível"))
    else:
        pcdts = conitec.get("pcdts_relacionados") or []
        if pcdts:
            nomes = "; ".join(p["nome"] for p in pcdts[:3])
            extra = f" (+{len(pcdts) - 3})" if len(pcdts) > 3 else ""
            rotulo_cid = f"para {cid} (conferir cobertura)" if cid else "relacionado(s)"
            linhas.append(("PCDT / Protocolo Clínico", f"🔎 {len(pcdts)} {rotulo_cid}", f"{nomes}{extra}"))
        else:
            linhas.append(
                (
                    "PCDT / Protocolo Clínico",
                    "— Nenhum vinculado automaticamente",
                    f"Conferir manualmente no portal da Conitec{f' para CID {cid}' if cid else ''}",
                )
            )

    # 5. Deliberação negativa expressa da Conitec
    if not conitec.get("ok"):
        linhas.append(("Deliberação negativa expressa (Conitec)", "⚠️ Indisponível", "Base Conitec indisponível"))
    elif conitec.get("tem_negativa_expressa"):
        negativas = [d for d in conitec.get("deliberacoes") or [] if d.get("negativa_expressa")]
        ult = negativas[0]
        linhas.append(
            (
                "Deliberação negativa expressa (Conitec)",
                "🚨 Sim",
                f"{len(negativas)} decisão(ões) de não incorporação (mais recente: {ult['data_decisao']} — {_escapar_celula(ult['indicacao'], 90)})",
            )
        )
    elif conitec.get("deliberacoes"):
        linhas.append(
            (
                "Deliberação negativa expressa (Conitec)",
                "Não",
                f"{len(conitec['deliberacoes'])} demanda(s) registrada(s), sem decisão negativa expressa",
            )
        )
    else:
        linhas.append(
            (
                "Deliberação negativa expressa (Conitec)",
                "Não (sem demanda)",
                "Nenhuma demanda localizada no Controle de Demandas da Conitec",
            )
        )

    # 6. Tendência das Notas Técnicas do e-NatJus
    linhas.append(
        (
            f"Notas Técnicas e-NatJus ({enatjus.get('janela_meses', 24)} meses)",
            "📊 Resumo" if enatjus.get("ok") else "⚠️ Indisponível",
            _resumo_tendencia_enatjus(enatjus),
        )
    )

    return linhas


def _bloco_complemento_padrao(med: str, cid: str | None) -> str:
    """Esqueleto de complementação técnico-científica preenchido pelo agente via `esp-direito-sanitario`."""
    alvo_cid = f" para o CID **{cid}**" if cid else ""
    return "\n".join(
        [
            "",
            "> [!todo] Pendente de complementação técnico-científica (`esp-direito-sanitario`)",
            f"> Esta seção deve ser preenchida pelo agente com fontes verificáveis (bula Anvisa, PubMed/Cochrane, FDA/EMA, PCDT/SUS) antes do uso em decisão de mérito ou tutela{alvo_cid}.",
            "",
            "### 6.1 Caracterização farmacológica, bula e posologia (Anvisa)",
            "- **Mecanismo de ação / classe ATC:** _a preencher (bula profissional Anvisa)_.",
            "- **Indicações aprovadas em bula:** _a preencher_.",
            f"- **Enquadramento do caso{alvo_cid}:** _on-label ou off-label (justificar com base na bula)_.",
            "- **Posologia e modo de uso:** _indução, manutenção, via de administração, duração e ajustes_.",
            "- **Segurança, contraindicações e monitoramento:** _eventos adversos graves, alertas em bula e exames de seguimento_.",
            "",
            "### 6.2 Estimativa de custo anual do tratamento (PMVG × posologia)",
            "- **Cálculo (via Python, usando menor PMVG aplicável na Seção 5):** _unidades/mês × 12 × PMVG (indicar se incide ICMS 0% / CONFAZ 87) — referência para Tema 1.234/STF e art. 292, § 2º, CPC_.",
            "",
            "### 6.3 Situação regulatória internacional (FDA, EMA, PMDA/NICE)",
            "- **Aprovações e indicações:** _datas de aprovação, restrições e estudos pivotais de suporte_.",
            "",
            "### 6.4 Evidências científicas de eficácia e segurança (Tema 6/STF — MBE)",
            "- **Ensaios clínicos randomizados (ECR) pivotais:** _referência, desenho, população, intervenção × comparador, desfecho primário/secundário e eventos adversos_.",
            "- **Revisões sistemáticas e metanálises:** _síntese e grau de certeza da evidência (GRADE)_.",
            "- **Estudos específicos para uso *off-label* (se aplicável):** _delimitar se há ECR/metanálise na indicação pretendida ou apenas estudos observacionais/séries de casos_.",
            "",
            "### 6.5 Alternativas terapêuticas no SUS e excepcionalidade (Tema 6/STF)",
            "- **Tratamento padrão disponível no SUS/PCDT:** _listar alternativas padronizadas_.",
            "- **Comparativo clínico:** _equivalência, superioridade comprovada ou justificativa de inadequação/intolerância/falha terapêutica_.",
            "",
        ]
    )


def renderizar_markdown(
    resultado: dict[str, Any],
    *,
    titulo: str,
    agente: str,
    created: str | None = None,
    bloco_agente_existente: str | None = None,
) -> str:
    """Renderiza o Relatório Técnico Preliminar na moldura de `referências locais Pronta/`."""
    consulta = resultado["consulta"]
    anvisa = resultado["anvisa"]
    cmed = resultado.get("cmed") or {"ok": False, "erro": "Não consultado", "apresentacoes": []}
    conitec = resultado["conitec"]
    enatjus = resultado["enatjus"]
    alertas = resultado.get("alertas") or []

    hoje = consulta["data_consulta"]
    data_criacao = created or hoje
    cid = consulta.get("cid")
    dosagem = consulta.get("dosagem")
    med = consulta["medicamento"]
    pa_inf = consulta["principio_ativo_inferido"]

    fontes_ok = []
    if anvisa.get("ok"):
        fontes_ok.append("anvisa")
    if cmed.get("ok"):
        fontes_ok.append("cmed")
    if conitec.get("ok"):
        fontes_ok.append("conitec")
    if enatjus.get("ok"):
        fontes_ok.append("enatjus")
    if not fontes_ok:
        fontes_ok = ["anvisa", "cmed", "conitec", "enatjus"]

    alcance = f"Anvisa, CMED/PMVG, Conitec/RENAME 2024 e e-NatJus ({enatjus.get('janela_meses', 24)} meses) em {hoje}"

    linhas: list[str] = [
        "---",
        f'title: "{titulo}"',
        f"created: {data_criacao}",
        f"updated: {hoje}",
        f'ai-agent: "{agente}"',
        "tags:",
        "  - d/library",
        "  - t/research",
        "field:",
        '  - "[[Direito Sanitário]]"',
        "fontes:",
        *[f"  - {f}" for f in fontes_ok],
        f'alcance: "{alcance}"',
        "revisao: bruta",
        f'medicamento: "{med}"',
    ]
    if cid:
        linhas.append(f'cid: "{cid}"')
    if dosagem:
        linhas.append(f'dosagem: "{dosagem}"')
    linhas.append("---")
    linhas.append("")
    linhas.append(f"# {titulo}")
    linhas.append("")

    # Bloco 1: Como foi feita (moldura Pesquisa Pronta)
    origem_anvisa = "cache" if anvisa.get("do_cache") else "download"
    origem_cmed = "cache" if cmed.get("do_cache") else "download"
    origem_conitec = "cache" if conitec.get("do_cache") else "download"
    origem_enatjus = "cache" if enatjus.get("do_cache") else "consulta direta"
    linhas.extend(
        [
            "> [!info] Como foi feita",
            f"> Triagem automatizada (`CLI saude triagem`) em **{hoje}** para **{med}**"
            + (f" (princípio ativo inferido: **{pa_inf}**)" if pa_inf.lower() != med.lower() else "")
            + (f", CID-10 **{cid}**" if cid else "")
            + (f", dosagem/apresentação **{dosagem}**" if dosagem else "")
            + ".",
            f"> Fontes determinísticas: **Anvisa** ({origem_anvisa}, {_formatar_timestamp(anvisa.get('atualizado_em'))}), "
            f"**CMED/PMVG** ({origem_cmed}, {_formatar_timestamp(cmed.get('atualizado_em'))}), "
            f"**Conitec/RENAME/PCDT** ({origem_conitec}, {_formatar_timestamp(conitec.get('atualizado_em'))}) e "
            f"**e-NatJus/CNJ** ({origem_enatjus}, {_formatar_timestamp(enatjus.get('atualizado_em'))}).",
            "> **LGPD:** consulta restrita a metadados públicos de medicamentos e CID-10; nenhum dado pessoal ou número de processo judicial foi enviado ou gravado.",
            "",
        ]
    )

    # Bloco 2: Alcance e cautelas + Alertas de limitação
    linhas.append("> [!warning] Alcance, cautelas e alertas de limitação")
    linhas.append(
        "> Os blocos 1 a 5 são extraídos de bases oficiais públicas (`revisao: bruta`). A Seção 6 reúne a análise técnico-científica complementar (bula, posologia, custo anual, estudos clínicos, *off-label* e alternativas no SUS), conduzida pelo agente via skill `esp-direito-sanitario`."
    )
    if alertas:
        for alerta in alertas:
            linhas.append(f"> - {alerta}")
    else:
        linhas.append("> - Todas as fontes determinísticas responderam normalmente sem alertas de indisponibilidade.")
    linhas.append("")

    # Seção 1: Checklist Temas 6 e 1.234
    linhas.append("## 1. Checklist Temas 6 e 1.234 (STF)")
    linhas.append("")
    linhas.append("| Parâmetro | Situação | Detalhamento |")
    linhas.append("|---|---|---|")
    for param, sit, det in _montar_checklist(resultado):
        linhas.append(f"| {param} | {sit} | {_escapar_celula(det, 210)} |")
    linhas.append("")

    # Seção 2: Conitec, RENAME e PCDT
    linhas.append("## 2. Conitec, RENAME e PCDT")
    linhas.append("")
    if not conitec.get("ok"):
        linhas.append(f"> [!danger] Fonte Conitec/MS indisponível: {conitec.get('erro')}")
        linhas.append("")
    else:
        ren = conitec.get("rename") or []
        if ren:
            linhas.append("### Enquadramento na RENAME 2024")
            linhas.append("")
            linhas.append("| DCB | Componente | Grupo CEAF | Documento Norteador |")
            linhas.append("|---|---|---|---|")
            for r in ren[:15]:
                linhas.append(
                    f"| {_escapar_celula(r.get('dcb'))} | {_escapar_celula(r.get('componente'))} "
                    f"| {_escapar_celula(r.get('grupo_ceaf') or '—')} | {_escapar_celula(r.get('documento_norteador') or '—')} |"
                )
            linhas.append("")

        delibs = conitec.get("deliberacoes") or []
        linhas.append("### Deliberações da Conitec")
        linhas.append("")
        if delibs:
            linhas.append("| Data decisão | Protocolo | Tecnologia | Indicação | Status | Portal |")
            linhas.append("|---|---|---|---|---|---|")
            for d in delibs[:20]:
                linhas.append(
                    f"| {d['data_decisao']} | {d['data_protocolo']} | {_escapar_celula(d['nome_tecnologia'], 60)} "
                    f"| {_escapar_celula(d['indicacao'], 110)} | {_escapar_celula(d['status'], 80)} "
                    f"| [Conitec]({d['link']}) |"
                )
        else:
            linhas.append(f"Nenhuma deliberação localizada no Controle de Demandas da Conitec para **{med}**.")
        linhas.append("")

        pcdts = conitec.get("pcdts_relacionados") or []
        if pcdts:
            linhas.append("### PCDTs relacionados")
            linhas.append("")
            for p in pcdts:
                linhas.append(f"- **{p['tipo']}** — {p['nome']} (*{p['status']}*)")
            linhas.append("")

    # Seção 3: Notas Técnicas do e-NatJus
    linhas.append("## 3. Notas Técnicas do e-NatJus")
    linhas.append("")
    if not enatjus.get("ok"):
        linhas.append(f"> [!danger] Fonte e-NatJus indisponível: {enatjus.get('erro')}")
        linhas.append("")
    else:
        termo_res = enatjus.get("termo_resolvido") or med
        cid_res = enatjus.get("cid_resolvido")
        linhas.append(
            f"**Termo consultado:** `{termo_res}`"
            + (f" · **CID:** `{cid_res}`" if cid_res else "")
            + f" · **Tendência:** {_resumo_tendencia_enatjus(enatjus)}."
        )
        linhas.append("")
        notas = enatjus.get("notas") or []
        if notas:
            linhas.append("| Nº NT | Data | NATJus | CID | Conclusão | Link |")
            linhas.append("|---|---|---|---|---|---|")
            for nt in notas:
                link_md = f"[NT {nt['id']}]({nt['link']})" if nt.get("link") else "—"
                linhas.append(
                    f"| {nt['id']} | {nt['data']} | {_escapar_celula(nt['natjus'], 30)} "
                    f"| {_escapar_celula(nt['cid'], 80)} | {_escapar_celula(nt['conclusao'], 30)} | {link_md} |"
                )
        else:
            linhas.append(
                f"Nenhuma Nota Técnica encontrada nos últimos {enatjus.get('janela_meses', 24)} meses "
                f"para o recorte consultado ([Pesquisa Pública e-NatJus]({enatjus.get('portal')}))."
            )
        linhas.append("")

    # Seção 4: Registro e Protocolo na Anvisa
    linhas.append("## 4. Registro e Protocolo na Anvisa")
    linhas.append("")
    if not anvisa.get("ok"):
        linhas.append(f"> [!danger] Fonte Anvisa indisponível: {anvisa.get('erro')}")
        linhas.append("")
    else:
        regs = anvisa.get("registros") or []
        if regs:
            linhas.append(
                f"Localizados **{len(regs)}** registros (**{anvisa['ativos']}** válidos, **{anvisa['inativos']}** inativos/caducos). "
                f"Exibindo até 15 principais ([Portal Anvisa]({anvisa.get('portal')})):"
            )
            linhas.append("")
            linhas.append("| Nº Registro | Processo/Protocolo Anvisa | Nome Comercial | Princípio Ativo | Situação | Categoria | Finalização | Vencimento | Detentor |")
            linhas.append("|---|---|---|---|---|---|---|---|---|")
            for r in regs[:15]:
                linhas.append(
                    f"| {_escapar_celula(r['numero_registro'], 20)} | {_escapar_celula(r.get('numero_processo') or '—', 25)} "
                    f"| {_escapar_celula(r['nome_produto'], 40)} | {_escapar_celula(r['principio_ativo'], 45)} "
                    f"| {r['situacao']} | {_escapar_celula(r['categoria_regulatoria'], 20)} "
                    f"| {_escapar_celula(r.get('data_finalizacao') or '—', 15)} | {_escapar_celula(r.get('data_vencimento') or '—', 10)} "
                    f"| {_escapar_celula(r.get('empresa_detentora') or '—', 45)} |"
                )
        else:
            linhas.append(
                f"Nenhum registro localizado na base aberta da Anvisa para **{med}** "
                f"([Portal Anvisa]({anvisa.get('portal')}))."
            )
        linhas.append("")

    # Seção 5: Preços CMED / PMVG
    linhas.append("## 5. Preços CMED / PMVG (Anvisa)")
    linhas.append("")
    if not cmed.get("ok"):
        linhas.append(f"> [!danger] Fonte CMED indisponível: {cmed.get('erro')}")
        linhas.append("")
    else:
        aprs = cmed.get("apresentacoes") or []
        cap_pct = float(cmed.get("cap_percentual", 21.53))
        if aprs:
            linhas.append(
                f"Localizadas **{len(aprs)}** apresentação(ões) na tabela oficial CMED (`TA_PRECO_MEDICAMENTO.csv`). "
                f"PMVG calculado com CAP de **{cap_pct:.2f}%** (obrigatório em compras por decisão judicial — Resolução CMED nº 3/2011). "
                f"Exibindo até 15 de menor PMVG:"
            )
            linhas.append("")
            linhas.append("| Produto | Apresentação | Laboratório | Tipo | PF 18% | PMVG 0% | PMVG 18% | PMVG 20% | CAP / ICMS 0% / CONFAZ |")
            linhas.append("|---|---|---|---|---|---|---|---|---|")
            for a in aprs[:15]:
                flags = f"CAP:{a.get('cap') or '—'} / ICMS0:{a.get('icms_0') or '—'} / CFZ87:{a.get('confaz_87') or '—'}"
                linhas.append(
                    f"| {_escapar_celula(a['produto'], 35)} | {_escapar_celula(a['apresentacao'], 65)} "
                    f"| {_escapar_celula(a['laboratorio'], 35)} | {_escapar_celula(a['tipo_produto'], 18)} "
                    f"| {_formatar_reais(a.get('pf_18'))} | {_formatar_reais(a.get('pmvg_0'))} "
                    f"| {_formatar_reais(a.get('pmvg_18'))} | {_formatar_reais(a.get('pmvg_20'))} | {flags} |"
                )
        else:
            linhas.append(
                f"Nenhuma apresentação localizada na tabela aberta CMED para **{med}** "
                f"([Listas CMED]({cmed.get('portal')}))."
            )
        linhas.append("")

    # Seção 6: Complementação técnico-científica pelo agente (preservada entre atualizações)
    linhas.append("## 6. Complementação Técnico-Científica (Agente)")
    linhas.append(MARCADOR_AGENTE_INICIO)
    conteudo_agente = (
        bloco_agente_existente
        if bloco_agente_existente is not None
        else _bloco_complemento_padrao(med, cid)
    )
    linhas.append(conteudo_agente.strip("\n"))
    linhas.append(MARCADOR_AGENTE_FIM)
    linhas.append("")

    # Síntese (obrigatória pela moldura de Pesquisa Pronta)
    linhas.append("## Síntese")
    linhas.append("")
    partes_sintese: list[str] = []
    if anvisa.get("ok"):
        if anvisa.get("ativos", 0) > 0:
            partes_sintese.append(f"**{med}** possui registro sanitário válido na Anvisa ({anvisa['ativos']} ativo(s)).")
        else:
            partes_sintese.append(f"**{med}** não apresentou registro válido na base aberta da Anvisa.")
    if cmed.get("ok") and cmed.get("menor_pmvg_18") is not None:
        partes_sintese.append(
            f"Menor PMVG na tabela CMED: {_formatar_reais(cmed.get('menor_pmvg_0'))} (0%) / {_formatar_reais(cmed.get('menor_pmvg_18'))} (18%)."
        )
    if conitec.get("ok"):
        if conitec.get("rename"):
            comps = sorted({r.get("componente", "") for r in conitec["rename"] if r.get("componente")})
            partes_sintese.append(f"Consta na RENAME 2024 ({', '.join(comps)}).")
        elif conitec.get("tem_negativa_expressa"):
            partes_sintese.append("Há **decisão expressa de não incorporação pela Conitec** (atenção ao controle estrito de legalidade nos Temas 6 e 1.234/STF).")
        else:
            partes_sintese.append("Não consta na RENAME 2024; verificar enquadramento nos requisitos cumulativos dos Temas 6 e 1.234/STF.")
    if enatjus.get("ok"):
        partes_sintese.append(f"No e-NatJus: {_resumo_tendencia_enatjus(enatjus)}.")

    linhas.append(" ".join(partes_sintese) if partes_sintese else "Triagem concluída com indisponibilidade parcial das fontes; conferir alertas acima.")
    linhas.append("")
    return "\n".join(linhas)


def salvar_relatorio(
    resultado: dict[str, Any],
    config: dict[str, Any],
    *,
    raiz: Path | None = None,
    agente: str | None = None,
) -> tuple[Path, str]:
    """Salva o relatório na pasta padronizada, preservando `created` e o bloco do agente."""
    base = Path(raiz) if raiz is not None else localizar_raiz()
    consulta = resultado["consulta"]
    med_nome = consulta["medicamento"]
    titulo, destino = caminho_relatorio_padrao(med_nome, consulta.get("cid"), config, base)

    created_existente: str | None = None
    bloco_agente_existente: str | None = None
    if destino.is_file():
        texto_antigo = destino.read_text(encoding="utf-8", errors="replace")
        m_cr = _RE_CREATED.search(texto_antigo)
        if m_cr:
            created_existente = m_cr.group(1)
        m_ag = _RE_BLOCO_AGENTE.search(texto_antigo)
        if m_ag:
            bloco_agente_existente = m_ag.group(1)

    nome_agente = agente or config["saida"].get("agente_padrao", "Antigravity")
    conteudo = renderizar_markdown(
        resultado,
        titulo=titulo,
        agente=nome_agente,
        created=created_existente,
        bloco_agente_existente=bloco_agente_existente,
    )

    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(conteudo, encoding="utf-8")
    return destino, conteudo
