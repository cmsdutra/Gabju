# -*- coding: utf-8 -*-
"""
Módulo 3 (opcional) do motor de CNIS — `CLI cnis pdf-judicial`.
Converte a planilha final (.xlsx, saída do módulo 2 / `CLI cnis calcular`) num PDF formatado
para instrução em processo judicial: paisagem, ajustado à largura da página, com cabeçalho e
identificação do segurado repetidos em toda página de cada aba, área de impressão restrita ao
conteúdo real (sem as linhas em branco reservadas para expansão manual/RMI viram páginas vazias),
e rodapé com numeração de página.

Requer LibreOffice instalado localmente (binário `soffice`) — só ele avalia as fórmulas da
planilha e converte para PDF preservando a formatação. Nunca falha silenciosamente: se o
binário não for encontrado, informa exatamente isso e para.
"""

import os
import sys
import shutil
import argparse
import subprocess
import tempfile

import openpyxl
from openpyxl.utils import get_column_letter

# Ordem de exibição das abas no PDF consolidado (mesma da planilha gerada por calculo.py)
ORDEM_ABAS = ["Quadro-Resumo", "Tempo de Contribuição", "RMI", "Parâmetros"]

# Linhas de cabeçalho a repetir em toda página impressa de cada aba — acopladas ao layout fixo
# gerado por gerar_planilha_excel() em calculo.py (título + subtítulo + painel-resumo +
# cabeçalho de tabela); ajustar aqui se aquele layout mudar.
LINHAS_TITULO = {
    "Quadro-Resumo": None,
    "Tempo de Contribuição": "1:4",
    "RMI": "1:10",
    "Parâmetros": "1:3",
}


def _localizar_soffice() -> str:
    """Localiza o binário do LibreOffice. Levanta RuntimeError com mensagem explícita se ausente
    — nunca deve travar silenciosamente esperando um binário que não existe."""
    for nome in ("soffice", "libreoffice"):
        caminho = shutil.which(nome)
        if caminho:
            return caminho
    candidatos_windows = [
        r"C:\Program Files\LibreOffice\program\soffice.exe",
        r"C:\Program Files (x86)\LibreOffice\program\soffice.exe",
    ]
    for c in candidatos_windows:
        if os.path.exists(c):
            return c
    raise RuntimeError(
        "LibreOffice (binário 'soffice') não encontrado no PATH nem nos caminhos padrão do Windows. "
        "Instale o LibreOffice (https://www.libreoffice.org/download/) para gerar o PDF — é ele quem "
        "avalia as fórmulas da planilha e faz a conversão preservando a formatação; não há alternativa "
        "sem instalação neste módulo."
    )


def _ultima_linha_com_conteudo(ws, coluna_referencia: int = 1) -> int:
    """
    Última linha com conteúdo real numa coluna de referência (ex.: coluna B/"Competência" da
    aba RMI, que só é populada para competências efetivas). Necessário porque algumas abas têm
    formatação (borda) pré-aplicada a linhas reservadas muito além do conteúdo real (ex.: aba RMI,
    reservada até a linha 637) — usar ws.max_row ali incluiria dezenas de páginas quase vazias.
    """
    for r in range(ws.max_row, 0, -1):
        if ws.cell(row=r, column=coluna_referencia).value not in (None, ""):
            return r
    return ws.max_row


def preparar_workbook_para_pdf(xlsx_path: str, tmp_path: str) -> None:
    wb = openpyxl.load_workbook(xlsx_path)

    for nome in ORDEM_ABAS:
        if nome not in wb.sheetnames:
            continue
        ws = wb[nome]

        if nome == "RMI":
            # Coluna B = "Competência" (rmi_headers[1] em calculo.py) — só populada
            # para linhas de competência real, nunca nas linhas reservadas em branco.
            ultima_linha = _ultima_linha_com_conteudo(ws, coluna_referencia=2)
        else:
            ultima_linha = ws.max_row

        ws.page_setup.orientation = "landscape"
        ws.page_setup.fitToWidth = 1
        ws.page_setup.fitToHeight = 0
        ws.sheet_properties.pageSetUpPr.fitToPage = True
        ws.page_setup.paperSize = ws.PAPERSIZE_A4

        ws.print_options.gridLines = False
        ws.print_options.horizontalCentered = True

        ws.page_margins.left = 0.35
        ws.page_margins.right = 0.35
        ws.page_margins.top = 0.5
        ws.page_margins.bottom = 0.5
        ws.page_margins.header = 0.2
        ws.page_margins.footer = 0.2

        ultima_coluna_letra = get_column_letter(ws.max_column)
        ws.print_area = f"A1:{ultima_coluna_letra}{ultima_linha}"

        titulo = LINHAS_TITULO.get(nome)
        if titulo:
            ws.print_title_rows = titulo

        ws.oddFooter.center.text = "Página &P de &N"
        ws.oddFooter.center.size = 8

    # Nome do segurado (Quadro-Resumo!B5) para identificação no rodapé de cada página
    nome_segurado = ""
    if "Quadro-Resumo" in wb.sheetnames:
        nome_segurado = wb["Quadro-Resumo"]["B5"].value or ""
    for nome in ORDEM_ABAS:
        if nome in wb.sheetnames:
            wb[nome].oddFooter.right.text = f"{nome_segurado} — Planilha de Cálculos do TC e da RMI" if nome_segurado else "Planilha de Cálculos do TC e da RMI"
            wb[nome].oddFooter.right.size = 7

    wb._sheets = [wb[n] for n in ORDEM_ABAS if n in wb.sheetnames]
    wb.save(tmp_path)


def converter_para_pdf(tmp_xlsx_path: str, out_dir: str, soffice_bin: str) -> str:
    resultado = subprocess.run(
        [soffice_bin, "--headless", "--convert-to", "pdf", "--outdir", out_dir, tmp_xlsx_path],
        capture_output=True, text=True, timeout=180,
    )
    if resultado.returncode != 0:
        raise RuntimeError(f"Falha na conversão via LibreOffice (código {resultado.returncode}):\n{resultado.stdout}\n{resultado.stderr}")
    base = os.path.splitext(os.path.basename(tmp_xlsx_path))[0]
    pdf_gerado = os.path.join(out_dir, f"{base}.pdf")
    if not os.path.exists(pdf_gerado):
        raise RuntimeError(f"Conversão concluída mas PDF não encontrado em: {pdf_gerado}")
    return pdf_gerado


def main(argv=None):
    """Lê os argumentos e converte a planilha em PDF."""
    parser = argparse.ArgumentParser(
        prog="CLI cnis pdf-judicial",
        description="Módulo 3 (opcional): converte a planilha final (.xlsx) "
                     "num PDF em paisagem formatado para instrução em processo judicial (cabeçalhos "
                     "repetidos por página, sem páginas em branco das linhas reservadas)."
    )
    parser.add_argument("xlsx_path", help="Caminho da planilha final (.xlsx), saída de `CLI cnis calcular`.")
    parser.add_argument("--out", default=None, help="Caminho do PDF de saída. Padrão: mesmo nome/diretório do .xlsx, sufixo ' (Anexo).pdf'.")

    args = parser.parse_args(argv)

    xlsx_path = os.path.abspath(args.xlsx_path)
    if not os.path.exists(xlsx_path):
        print(f"Erro: Arquivo não encontrado: {xlsx_path}", file=sys.stderr)
        sys.exit(1)

    try:
        soffice_bin = _localizar_soffice()
    except RuntimeError as e:
        print(f"Erro: {e}", file=sys.stderr)
        sys.exit(1)

    out_dir = os.path.dirname(xlsx_path)
    base_name = os.path.splitext(os.path.basename(xlsx_path))[0]
    final_pdf = os.path.abspath(args.out) if args.out else os.path.join(out_dir, f"{base_name} (Anexo).pdf")

    print("[1/3] Ajustando layout de impressão (paisagem, cabeçalhos repetidos, área útil)...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_xlsx = os.path.join(tmp_dir, "_para_pdf.xlsx")
        preparar_workbook_para_pdf(xlsx_path, tmp_xlsx)

        print("[2/3] Convertendo para PDF via LibreOffice...")
        pdf_tmp = converter_para_pdf(tmp_xlsx, tmp_dir, soffice_bin)

        print("[3/3] Salvando PDF final...")
        os.makedirs(os.path.dirname(final_pdf) or ".", exist_ok=True)
        shutil.move(pdf_tmp, final_pdf)

    print(f"\nSucesso! PDF gerado: {final_pdf}")


if __name__ == "__main__":
    sys.exit(main())
