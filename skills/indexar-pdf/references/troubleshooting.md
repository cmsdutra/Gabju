# Troubleshooting — extrair-pje

## Windows: Tesseract instalado, mas ausente do `PATH`

Sintoma: `Get-Command tesseract.exe` falha, embora o binário exista em `%LOCALAPPDATA%\Programs\Tesseract-OCR\tesseract.exe` (instalação por usuário). Antes de reinstalar, teste esse caminho e os diretórios usuais em `C:\Program Files`; encontrado o executável, invoque-o pelo caminho absoluto ou acrescente sua pasta ao `PATH` da sessão.

## Fase 1 aborta "nenhuma peça identificada" mesmo com Tesseract instalado

Causa: PDF com fonte de encoding corrompido — a página renderiza visualmente correta, mas `page.get_text()` devolve caracteres embaralhados (mapeamento glifo→unicode quebrado, não ruído de OCR). A Fase 1 (TOC e varredura de cabeçalho) depende só de texto nativo; nunca aciona OCR, então nem chega às Fases 3/4 onde o Tesseract entraria.

Diagnóstico: renderizar 1-2 páginas com PyMuPDF (`get_pixmap`) e comparar visualmente com `page.get_text()` — se a imagem é legível e o texto é sopa de símbolos/maiúsculas sem sentido, é isso (`pdftotext` do Poppler reproduz o mesmo problema, não é bug do PyMuPDF).

Resolução: já corrigido no pipeline — `phase1_mapping.py` tem uma Estratégia 3 (`_mapear_por_ocr`) que OCRiza a faixa de cabeçalho de cada página quando a varredura nativa não acha nenhuma peça. `main.py` detecta `metodo_identificacao == "varredura_ocr"` em qualquer peça e propaga `forcar_ocr=True` para `phase3_extract.extrair_peca`, forçando OCR em toda página do documento (mesmo sem imagem/vetor — o Tesseract lê o glifo renderizado, não depende do mapeamento da fonte). Sem esse flag, os critérios estatísticos de página (`MIN_USEFUL_ALPHANUM_CHARS` etc.) aprovam o texto corrompido como "sólido", porque é substituição de caractere consistente (não ruído aleatório) e preserva contagens normais de palavras/caracteres.

Pré-requisito: Tesseract com `por` instalado (ver `módulo local` § PDF e OCR); sem ele, a varredura OCR de cabeçalho registra o erro no log e não identifica peças.

## `verificar_textos.py aplicar` recusa "página não encontrada" em página roteada a manuscrito

Causa: `_RE_MARCADOR` só reconhecia `[--- CONTEÚDO EXTRAÍDO POR OCR|VISÃO ---]`, não o marcador `[--- PENDENTE PARA VISÃO ---]` que `phase5_persist.py` grava para páginas roteadas a manuscrito. Quando a segmentação cai no modo `marcador_aproximado` (cobertura de rodapé <80%), a página pendente simplesmente não aparece nos segmentos — `aplicar` não a localiza. Já corrigido (regex aceita ambos, fonte `"pendente"` como fallback).

## `verificar_textos.py` usa número de página de OUTRO documento (modo "rodape")

Causa: quando uma peça reproduz cópia de outro processo/documento já paginado (comum em anexos, ofícios, cópias de autos — o documento citado mantém seu próprio rodapé "Num. X - Pág. Y" dentro do texto da peça), a segmentação em modo `rodape` contava QUALQUER rodapé do texto, não só o da peça-alvo. Isso inflava `paginas_rodape` e podia até ativar o modo rodapé usando os números de página do documento citado em vez dos da própria peça — `aplicar --pagina N` então mirava a página errada ou nenhuma. Já corrigido: `segmentar()` recebe `num_peca` e filtra rodapés pelo `Num.` da própria peça antes de contar/mapear.

Ao usar `aplicar` em peça com esse padrão, sempre confirmar visualmente (render da página) que o `--pagina` informado bate com o footer físico antes de aplicar — a chave usada é a que a própria segmentação reporta (`--num`/`--pagina`), que pode ser o índice relativo (modo marcador) ou o número absoluto do rodapé da peça (modo rodape), nunca calcule à mão qual seria.

## `aplicar` recusa splice: "arrasta texto da página seguinte (sem marcador próprio)"

Causa: segmentação `marcador_aproximado` (peça sem rodapés `Num. X - Pág. N` confiáveis) + página-alvo não é a última nem a seguinte tem marcador OCR/visão próprio → `aplicar` não sabe onde termina o bloco, recusa por segurança.

Resolução manual (única via nesse caso, apesar da orientação geral de não editar `.txt` à mão):

1. Ler o `.txt` inteiro (`Read`, não só a página) e localizar:
   - início: linha `[--- CONTEÚDO EXTRAÍDO POR OCR | PÁG. N ---]` (ou `VISÃO`);
   - fim: linha de rodapé `Num. <peça> - Pág. N` que fecha essa mesma página (não a próxima).
2. Confirmar visualmente (imagem renderizada) que o conteúdo entre início e fim pertence só à página N — rodapés de sistema (`Este documento foi gerado...`, `Assinado eletronicamente por...`) ficam dentro do bloco, antes do `Num.`.
3. Substituir via `Edit` o bloco completo (marcador → rodapé `Num.`) por:
   `[--- CONTEÚDO EXTRAÍDO POR VISÃO | PÁG. N ---]\n\n<transcrição>\n\nNum. <peça> - Pág. N`
   — mesmo formato que `aplicar` geraria, para manter compatibilidade com reexecuções futuras do verificador.
4. Rodar `verificar_textos.py` de novo para confirmar página como `ok`/`transcrito_por_visao`.

Nunca calcule o fim do bloco por contagem de linhas ou estimativa — sempre ancorar no rodapé `Num. <peça> - Pág. N` real do texto.

## Peça com texto vetorial (curvas): triagem aprova página "vazia", `aplicar` recusa "página 1 não encontrada"

Sintoma: `.txt` da peça contém só o rodapé de sistema (`Este documento foi gerado pelo usuário ...`) repetido 1×/página; `ocr_autocheck.json` = `nao_necessario`, páginas `aprovada: true` (~400 chars, `cobertura_imagem` ≈ 0,01); verificador → `texto_vazio_ou_minimo`, pág. `?`, `--render` gera 0 imagens; `aplicar` → `página 1 não encontrada` (sem rodapé `Num.` nem marcador → nenhum segmento).

Causa: PDF com texto desenhado como vetores (laudos/planilhas exportados de editores gráficos). Rodapé de sistema do PJe não é removido como ruído → conta como texto útil → página aprovada, OCR não acionado. Diagnóstico: `page.get_drawings()` com centenas/milhares de itens + `get_text()` só com rodapé.

Resolução (validada):
1. Renderizar as páginas com PyMuPDF (`pagina_inicial + rel - 1`, 0-based) em `source/vision_pending/<num>_p<NNN>.png` e ler por visão.
2. Reescrever o `.txt` inteiro (conteúdo original = só rodapés, nada a preservar), 1 bloco/página no formato de `aplicar`: `[--- CONTEÚDO EXTRAÍDO POR VISÃO | PÁG. N ---]\n\n<transcrição>\n\n<rodapés de sistema>\n\nNum. <peça> - Pág. N`.
3. Rodar o verificador → páginas `transcrito_por_visao`.

Tabelas numéricas densas (memória de cálculo mês a mês): transcrever cabeçalho, linhas-âncora e totais, marcando explicitamente `[Transcrição parcial ...]` no bloco.

## Fonte sem mapeamento Unicode em PDF com TOC: peça aprovada, verificador `ilegivel`, `--render` gera 0 imagens

Sintoma: `.txt` = sopa de símbolos (pode ter bytes NUL), só o rodapé de sistema legível; `ocr_autocheck.json` = `nao_necessario`; verificador → `ilegivel`, `excesso_simbolos`, pág. `?`. Visto em petição SEI/DPU impressa em PDF.

Causa: mesma fonte corrompida de "Fase 1 aborta", mas TOC nativa identifica as peças → `varredura_ocr` não ocorre, `forcar_ocr` não é propagado, triagem aprova.

Resolução (validada): igual a "Peça com texto vetorial" (render + visão + reescrita do `.txt` inteiro; texto original sem nada a preservar). `Edit`/`Write` recusam arquivo com NUL → gravar transcrição em temporário e sobrescrever via `[System.IO.File]::WriteAllText` (UTF-8 sem BOM).

## Falso positivo recorrente: planilha numérica nativa classificada `ilegivel`

Calculadoras Price/SAC, PEF/demonstrativos da CEF e similares, com texto nativo íntegro, saem `ilegivel` (`poucas_palavras_reais`, `sem_palavras_funcionais`) por serem só números. Conferir o início do `.txt`: valores legíveis → dispensar visão e reportar como falso positivo.

## `.txt` avulso (peça fora do PDF) a incluir no índice → `extrair_pje.py consultar --indice <index.json> listar` quebra com `TypeError: NoneType.__format__`

Causa: `cmd_listar` formata `num_paginas` com `:>4`; entrada manual com `num_paginas: null` derruba a listagem (`verificar_textos.py` tolera).

Resolução (validada): copiar o `.txt` para `source/texts/<num>.txt` (original fica em `raw/`) e inserir no `index.json`, ordenado por `num`: `pagina_inicial`/`pagina_final` = `null`, `num_paginas` = `0`, `metodo_identificacao` = `"txt_avulso"`, `data` só se constar do texto; `total_pecas` recalculado. Reportar ao usuário que a peça não tem página física no PDF.