"""Varredura determinística de prompt injection (veio da skill `detectar-prompt-injection`).

Localiza padrões e devolve trechos higienizados; não interpreta o conteúdo. A
classificação final é do agente, conforme a skill.

Módulos:
    padroes    -> caracteres, expressões regulares e severidade de cada regra
    achado     -> `Achado` e higienização do trecho
    texto      -> varredura de texto
    pdf        -> varredura de PDF (PyMuPDF)
    varredura  -> escolha dos arquivos, `varrer()` e relatório em texto
    comandos   -> comando de terminal `injecao varrer`
"""

from injecao.achado import Achado
from injecao.varredura import relatorio_texto, varrer

__all__ = ["Achado", "relatorio_texto", "varrer"]
