# Detecção de Manuscrito — Fase 3

## Visão Geral

Detecção automática de páginas manuscritas ou mistas durante a extração nativa de texto (Fase 3), usando análise de características visuais com OpenCV.

**Objetivo**: Evitar processamento ineficiente por OCR em páginas com conteúdo manuscrito, que o Tesseract não consegue ler bem.

**Acurácia**: ~80% sem treinamento de ML; suficiente para filtro inicial.

## Implementação

### Módulo Principal
- **Arquivo**: `skills/indexar-pdf/scripts/pje/utils/detectar_manuscrito.py`
- **Função principal**: `detectar_manuscrito(imagem_cv2, threshold_manuscrito=0.6, threshold_misto=0.55)`
- **Entrada**: Imagem em escala de cinza (numpy array, OpenCV format)
- **Saída**: dict com tipo (`manuscrito` | `misto` | `texto_impresso`), score, motivos e detalhes

### Integração na Fase 3
- **Arquivo modificado**: `phases/phase3_extract.py`
- **Ponto de integração**: Função `_avaliar_pagina()`
- **Comportamento**: o detector roda **somente em páginas que já foram reprovadas** na triagem de texto nativo. Ele é um **roteador**, não um critério de reprovação — nunca descarta uma camada de texto nativa boa.
- **Efeito**: em página já reprovada, `manuscrito` acrescenta o motivo `manuscrito_detectado` e vai direto para `vision_pending/`; `misto` apenas consta do diagnóstico (`triagem_nativa[].manuscrito` em `ocr_autocheck.json`) e não roteia nada.

> [!danger] Regressão corrigida em 2026-09-14 — não reintroduzir
> A versão original chamava o detector **antes** de avaliar o texto nativo, em **toda** página, e tratava `misto` como motivo de reprovação. Como `aprovada = not motivos`, qualquer página classificada `misto` ia para OCR — inclusive páginas 100% nativas, sem imagem alguma.
>
> O score é **enviesado para cima em texto impresso nítido**: o termo `stroke_variance` (desvio-padrão do Laplaciano) cresce justamente com a nitidez dos glifos, e o termo de linhas retas satura em zero numa página densa de texto. Medição real numa página nativa de petição, sem nenhuma imagem: `score = 0.402` (`stroke_variance = 61.25`, `avg_rectangularity = 0.506`) — acima do limiar `misto` de 0.3. Ou seja: **quanto melhor a página, maior o score de "manuscrito"**.
>
> Consequência em produção: o texto nativo era jogado fora e substituído por OCR do Tesseract em praticamente todo o processo — mais lento e de qualidade inferior ao texto que o PyMuPDF já tinha entregue.
>
> Enquanto os pesos não forem recalibrados com amostras reais rotuladas, **não** volte a usar `misto` para rotear nada, nem a rodar o detector antes da triagem textual.

## Métricas Usadas

A detecção combina 4 características visuais:

| Métrica | Descrição | Peso |
|---------|-----------|------|
| **Edge Density** | Densidade de bordas detectadas por Canny | 20% |
| **Rectangularity** | Proporção de contornos que são retangulares | 35% |
| **Stroke Variance** | Variação de espessura de traço (Laplacian) | 35% |
| **Line Density** | Densidade de linhas retas (Hough Transform) | 10% |

**Intuição**:
- Manuscrito tem padrões de bordas mais ricos e irregulares
- Texto impresso tem contornos mais retangulares
- Manuscrito varia mais em espessura de traço
- Texto impresso tem mais linhas retas uniformes

## Classificação

```python
score = (
    (1 - avg_rectangularity) * 0.35 +     # Contornos menos retangulares
    (stroke_variance / 100) * 0.35 +      # Variação maior de traço  
    (edge_density * 2) * 0.20 +           # Densidade de bordas
    (1 - min(linha_densidade / 0.05, 1.0)) * 0.10  # Menos linhas retas
)

if score > 0.6:
    tipo = "manuscrito"
elif score > 0.55:
    tipo = "misto"
else:
    tipo = "texto_impresso"
```

### Recalibração de 2026-09-14

Amostra real arquivada fora de `pasta de trabalho`: 45 páginas PJe já reprovadas pela triagem nativa com diagnóstico de manuscrito registrado em `ocr_autocheck.json`. Resultado: todas ficaram como `misto`, nenhuma como `manuscrito`; distribuição de score `min=0.3239`, `p50=0.4822`, `p90=0.4997`, `max=0.5071`.

Regra aplicada: manter `HANDWRITING_MANUSCRIPT_THRESHOLD = 0.6` e elevar `HANDWRITING_MIXED_THRESHOLD = 0.55`. A classe `misto` segue apenas diagnóstica; não reativar roteamento por `misto` sem amostra real rotulada que demonstre separação estável entre impresso nítido e escrita manual.

## Casos de Uso

### ✓ Detecta bem
- Páginas inteiramente manuscritas (assina-duras, anotações)
- Páginas com muito conteúdo manuscrito e pouco impresso
- Documentos históricos com caligráfica
- Anotações à mão sobre documentos escaneados

### ⚠️ Ambíguo (misto)
- Formulários preenchidos à mão
- Documentos com cabeçalho impresso + corpo manuscrito
- Mistura de datilografia antiga com anotações

### ✗ Pode falhar
- Texto impresso muito light ou desbotado
- Documentos com muito ruído/granulação
- Caracteres manuscritos muito formais (parecem impressos)

## Próximos Passos Sugeridos

1. **Integração com Phase 4 (OCR)** — feito em 2026-09-14
   - Motivo `manuscrito_detectado` roteia direto para `vision_pending/`
   - A página é renderizada e marcada como pendente de visão, sem tentativa prévia de OCR por Tesseract
   - A rede de segurança `verificar_textos.py` (SKILL.md §3.1) continua obrigatória para OCR degenerado e demais falhas linguísticas

2. **Refinamento** — prioritário antes de reativar o roteamento por `misto`
   - Coletar exemplos reais rotulados de manuscrito para falsos negativos/positivos
   - Recalibrar os pesos se aparecer amostra rotulada suficiente; `stroke_variance` segue suspeito de sinal invertido na prática (ver callout de regressão acima)
   - ~~Adicionar config no `config.py`~~ — feito: `DETECTAR_MANUSCRITO`, `HANDWRITING_MANUSCRIPT_THRESHOLD`, `HANDWRITING_MIXED_THRESHOLD`, `HANDWRITING_DPI`

3. **Versão 2.0 (opcional)**
   - Usar modelo leve pré-treinado de classificação (ex: ONNX)
   - Combinar OpenCV + modelo para ~95% acurácia
   - Ativar apenas se necessário (trade-off: velocidade vs. acurácia)

## Configuração

### Dependências
- `opencv-python` (cv2)
- `numpy`
- `PIL` (já incluída como `Pillow`)
- `fitz` (PyMuPDF)

Todas declaradas em `módulo local`.

### Thresholds (em `config.py`)
```python
# Limites de classificação de manuscrito
HANDWRITING_MANUSCRIPT_THRESHOLD = 0.6   # Score acima = manuscrito
HANDWRITING_MIXED_THRESHOLD = 0.55       # Score entre = misto
HANDWRITING_DPI_FOR_DETECTION = 150      # DPI de renderização para análise
```

## Testes

### Teste Manual
```python
from utils.detectar_manuscrito import detectar_manuscrito_em_pagina_fitz
import fitz

doc = fitz.open('processo.pdf')
result = detectar_manuscrito_em_pagina_fitz(doc[0])
print(result)
# {'tipo': 'manuscrito', 'score': 0.7234, 'motivos': [...], 'detalhes': {...}}
```

### Coletando Dados de Teste
Quando usar a skill em produção, guardar exemplos de:
- ✓ Verdadeiros positivos (detectou manuscrito, era mesmo)
- ✗ Falsos positivos (detectou manuscrito, não era)
- ✗ Falsos negativos (não detectou, era manuscrito)

Use para iterações futuras de threshold/pesos.

## Referências Técnicas

- [OpenCV Edge Detection (Canny)](https://docs.opencv.org/3.4/da/d22/tutorial_py_canny.html)
- [OpenCV Contours](https://docs.opencv.org/3.4/d3/dc0/group__imgproc__shape.html)
- [OpenCV Hough Line Transform](https://docs.opencv.org/3.4/d9/df8/group__imgproc__feature.html#gadf1dfa0c82c70f20204cabdecf87e094)
- [Laplacian Operator](https://en.wikipedia.org/wiki/Laplace_operator)

## Histórico

- **2026-09-01**: Implementação inicial (Opção 1 — OpenCV)
  - Motivo: Caso real de falha — OCR Tesseract não lia anotação manuscrita em peça 2280850062
  - Solução: Detectar e marcar no diagnostico, deixar para tratamento especial em Phase 4
- **2026-09-14**: Correção de regressão — detector rebaixado a roteador
  - Motivo: OCR estava sendo acionado em páginas com texto nativo perfeitamente extraível
  - Causa raiz: `misto` (falso positivo sistemático em impresso nítido) reprovava a página antes mesmo da triagem textual
  - Solução: detector passa a rodar só em página já reprovada; `misto` não roteia; thresholds movidos para `config.py`
- **2026-09-14**: Roteamento direto de manuscrito para visão
  - Motivo: Tesseract não resolve escrita manual; insistir em OCR atrasa e produz ruído
  - Solução: páginas com `manuscrito_detectado` saem de `paginas_ocr`, entram em `paginas_visao` e são renderizadas em `vision_pending/`
  - Recalibração: amostra real arquivada com 45 diagnósticos `misto` e score máximo 0.5071 → `HANDWRITING_MIXED_THRESHOLD = 0.55`; `manuscrito` permanece em 0.6
