"""Triagem técnico-regulatória de demandas de saúde (Anvisa, Conitec/RENAME/PCDT e e-NatJus).

Consulta fontes oficiais com cache SQLite, normalização farmacológica e fallback
por fonte, gerando Relatório Técnico Preliminar orientado pelos Temas 6 e 1.234
do STF e salvo em `referências locais Pronta/Direito Sanitário/`.
"""

from __future__ import annotations
