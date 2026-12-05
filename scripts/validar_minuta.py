#!/usr/bin/env python3
"""Conferência formal complementar; não certifica conformidade jurídica/narrativa."""

import argparse
import re
from pathlib import Path


REPORT = '## **RELATÓRIO**'
DELIB = '## **DELIBERAÇÃO JUDICIAL**'
IMPULSE = '## **PROVIDÊNCIAS DE IMPULSO PROCESSUAL**'
ENDINGS = {
    'sentenca': 'Vieram os autos conclusos para julgamento.\n\nÉ o relatório. **Passo a decidir**.',
    'saneamento': 'Vieram os autos conclusos para julgamento.\n\nÉ o relatório. **Passo a decidir**.',
    'tutela': 'Vieram os autos conclusos para decisão.',
    'interlocutoria': 'Vieram os autos conclusos.',
}


def roman(number):
    result = ''
    for value, symbol in ((1000, 'm'), (900, 'cm'), (500, 'd'), (400, 'cd'),
                          (100, 'c'), (90, 'xc'), (50, 'l'), (40, 'xl'),
                          (10, 'x'), (9, 'ix'), (5, 'v'), (4, 'iv'), (1, 'i')):
        while number >= value:
            result += symbol
            number -= value
    return result


NUMBERED_PARA_RE = re.compile(
    r'^\s*(?:\*\*)?\d+(?:\.\d+)*[.)](?:\*\*)?\s+\S|^\s*(?:\*\*)?\d+(?:\.\d+)*\s*-\s+\S'
)


def _has_numbered_paragraphs(block_text):
    for line in block_text.splitlines():
        stripped = line.lstrip()
        if not stripped or stripped.startswith(('>', '#')):
            continue
        if NUMBERED_PARA_RE.match(line):
            return True
    return False


def validate(text, scope='completa', act='sentenca'):
    text = text.replace('\r\n', '\n').strip()
    errors = []
    lines = text.splitlines()
    headings = [(i, line) for i, line in enumerate(lines) if line.startswith('## ')]
    for title in ([REPORT] if scope == 'relatorio' else
                  [DELIB, IMPULSE] if scope == 'dispositivo' else [REPORT, DELIB, IMPULSE]):
        if lines.count(title) != 1:
            errors.append(f'Título ausente ou duplicado: {title}')
    if re.search(r'^\s*//|<!--|</?(?:fase|loop|se|checkpoint|exemplo|t_sentenca|t_tutProv|t_interlocutoria|template)[\s>/\w-]', text, re.M):
        errors.append('Instrução ou tag de template presente no texto.')

    def block(title):
        if title not in lines:
            return ''
        start = lines.index(title) + 1
        stop = next((i for i, _ in headings if i >= start), len(lines))
        return '\n'.join(lines[start:stop]).strip()

    if scope in ('relatorio', 'completa'):
        report = block(REPORT)
        if not report.endswith(ENDINGS[act]):
            errors.append('Encerramento do relatório diverge do template do ato.')
        if re.search(r'^#{1,6}\s|^\s*(?:---|\*\*\*)\s*$', report, re.M):
            errors.append('Subtítulo ou separador indevido no relatório.')
        if _has_numbered_paragraphs(report):
            errors.append('Numeração de parágrafos indevida no relatório.')
        if scope == 'relatorio' and headings != [(0, REPORT)]:
            errors.append('Relatório isolado deve conter somente seu título.')

    if scope in ('dispositivo', 'completa'):
        if DELIB in lines and IMPULSE in lines and lines.index(DELIB) >= lines.index(IMPULSE):
            errors.append('Ordem das seções do dispositivo incorreta.')
        for title, kind in ((DELIB, 'letter'), (IMPULSE, 'roman')):
            body = block(title)
            markers = re.findall(r'^\s*(\*\*)?\(([^)]+)\)(\*\*)?', body, re.M)
            roots = []
            counts = {}
            for before, marker, after in markers:
                if before != '**' or after != '**':
                    errors.append(f'Marcador sem negrito em {title}: ({marker})')
                parts = marker.split('.')
                root = parts[0]
                if len(parts) == 1:
                    expected = chr(97 + len(roots)) if kind == 'letter' else roman(len(roots) + 1)
                    if root != expected:
                        errors.append(f'Sequência incorreta em {title}: esperado ({expected}), encontrado ({marker})')
                    roots.append(root)
                else:
                    parent = '.'.join(parts[:-1])
                    expected = counts.get(parent, 0) + 1
                    if parent not in counts or not parts[-1].isdigit() or parts[-1] != str(expected):
                        errors.append(f'Subitem fora de sequência ou sem pai: ({marker})')
                    counts[parent] = expected
                counts[marker] = 0
            if not roots:
                errors.append(f'Seção sem itens numerados: {title}')
        if not re.fullmatch(r'[^\n*]+, data de assinatura do sistema\.', lines[-1] if lines else ''):
            errors.append('Fechamento local/data ausente, formatado indevidamente ou com conteúdo posterior.')

    if scope == 'completa' and REPORT in lines and DELIB in lines:
        middle_lines = lines[lines.index(REPORT) + 1:lines.index(DELIB)]
        middle = [line for line in middle_lines if line.startswith('## ')]
        if not middle:
            errors.append('Seção de fundamentação/estrutura própria ausente entre relatório e deliberação.')
        if _has_numbered_paragraphs('\n'.join(middle_lines)):
            errors.append('Numeração de parágrafos indevida na fundamentação.')
        if lines[0] != REPORT:
            errors.append('Minuta deve iniciar pelo relatório, sem texto de apresentação.')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arquivo', type=Path)
    parser.add_argument('--escopo', choices=['completa', 'relatorio', 'dispositivo'], default='completa')
    parser.add_argument('--ato', choices=list(ENDINGS), default='sentenca')
    args = parser.parse_args()
    errors = validate(args.arquivo.read_text(encoding='utf-8'), args.escopo, args.ato)
    for error in errors:
        print(f'- {error}')
    if not errors:
        print('Sem erros nas verificações formais implementadas. Revisão por seção ainda obrigatória.')
    return 1 if errors else 0


if __name__ == '__main__':
    raise SystemExit(main())
