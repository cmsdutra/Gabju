"""Casos de regressão das falhas formais de montagem e numeração."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from validar_minuta import validate


REPORT = '''## **RELATÓRIO**

AUTORA ajuizou ação contra RÉU.

Vieram os autos conclusos para julgamento.

É o relatório. **Passo a decidir**.'''
DEVICE = '''## **DELIBERAÇÃO JUDICIAL**

Diante do exposto:

**(a)** **JULGO** procedente o pedido.

**(a.1)** **declarar** o direito.

## **PROVIDÊNCIAS DE IMPULSO PROCESSUAL**

A Secretaria deverá:

**(i)** **intimar** as partes.

**(ii)** **certificar** o trânsito.

[LOCALIDADE/UF], data de assinatura do sistema.'''
FULL = REPORT + '\n\n## **FUNDAMENTAÇÃO**\n\nRazões do julgamento.\n\n' + DEVICE


def test_valid_complete_and_partial_sections():
    assert validate(FULL) == []
    assert validate(REPORT, 'relatorio') == []
    assert validate(DEVICE, 'dispositivo') == []
    assert validate(FULL.replace('\n', '\r\n')) == []


@pytest.mark.parametrize('old,new', [
    ('**(a)**', '**(i)**'),
    ('**(ii)**', '**(iii)**'),
    ('**(ii)**', '**(i)**'),
    ('**(a.1)**', '**(a.2)**'),
    ('**(a.1)**', '**(b.1)**'),
    ('**(a)**', '(a)'),
    ('## **RELATÓRIO**', '# **RELATÓRIO**'),
    ('É o relatório. **Passo a decidir**.', 'É o relatório.'),
    ('Razões do julgamento.', '<checkpoint id="final">Conferir</checkpoint>'),
])
def test_rejects_formal_regressions(old, new):
    assert validate(FULL.replace(old, new))


def test_rejects_signature_duplicate_heading_and_report_subheading():
    assert validate(FULL + '\nJuiz Federal')
    assert validate(FULL + '\n## **DELIBERAÇÃO JUDICIAL**')
    assert validate(REPORT.replace('AUTORA', '### Fase postulatória\n\nAUTORA'), 'relatorio')


@pytest.mark.parametrize('act,ending', [
    ('tutela', 'Vieram os autos conclusos para decisão.'),
    ('interlocutoria', 'Vieram os autos conclusos.'),
])
def test_respects_act_specific_report_ending(act, ending):
    report = '## **RELATÓRIO**\n\nContexto.\n\n' + ending
    assert validate(report, 'relatorio', act) == []
    assert validate(report, 'relatorio', 'sentenca')


def test_full_requires_middle_section():
    assert validate(REPORT + '\n\n' + DEVICE)


def test_rejects_numbered_paragraphs_in_report_and_fundamentacao():
    assert validate(FULL.replace('Razões do julgamento.', '1. Razões do julgamento.'))
    assert validate(FULL.replace('Razões do julgamento.', '**1.** Razões do julgamento.'))
    assert validate(REPORT.replace('AUTORA', '1. AUTORA'), 'relatorio')
    # Blockquotes (literal citations) may contain numbered items without false positive
    quoted = FULL.replace('Razões do julgamento.', 'Conforme decisão:\n\n> 1. Texto citado literalmente.')
    assert validate(quoted) == []
