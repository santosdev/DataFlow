# DataFlow

Sistema web em Python para importar, diagnosticar, tratar, analisar e exportar planilhas (CSV e XLSX), feito para quem trabalha com planilhas brasileiras no dia a dia e não é programador.

Projeto de portfólio da **Tech Resolute**.

## O problema

Planilhas reais chegam sujas: CSV em `latin-1` com acentos quebrados, separador `;`, valores como `R$ 3.500,00` guardados como texto, datas misturando `10/12/2026` e `2026-12-11`, nomes com espaços sobrando, `joão` e `João` contados como clientes diferentes, linhas duplicadas. Arrumar isso no Excel é manual, repetitivo e fácil de errar, e quase nunca fica registrado o que foi alterado.

O DataFlow resolve isso em um fluxo guiado: mostra os problemas, propõe os tratamentos com prévia do impacto, aplica só o que o usuário confirmar (sempre sobre uma cópia), calcula indicadores e gera arquivos prontos para o Excel em português, com o registro de tudo o que foi feito.

## Telas

| Tela | O que faz |
|---|---|
| **Dashboard** | Totais de arquivos, registros, problemas e correções, últimas importações e gráfico de processamentos por dia, lidos do histórico. |
| **Importar** | Upload de `.csv` ou `.xlsx` (até 50 MB). Detecta codificação e separador do CSV, deixa escolher a aba do XLSX e mostra prévia com linhas, colunas, tipo detectado de cada coluna e as primeiras linhas. |
| **Diagnóstico** | Só leitura: vazios por coluna (quantidade e %), duplicatas (linha inteira ou por colunas-chave), colunas de texto que parecem número ou data, espaços extras e variação de maiúsculas e minúsculas. |
| **Tratamento** | Aparar espaços, padronizar caixa, converter moeda/número e data no formato brasileiro, preencher vazios, remover linhas vazias e duplicatas. Cada operação mostra a prévia do impacto antes de confirmar; dá para desfazer a última ou voltar ao original. Comparação antes e depois. |
| **Análises** | O usuário mapeia as colunas (valor, data, categorias) e vê total, média, maior e menor valor, ranking por categoria (soma ou quantidade) e evolução por mês, com gráficos Plotly. Funciona para vendas, funcionários ou qualquer planilha, sem código específico. |
| **Relatórios** | Downloads: Excel com abas `Dados`, `Resumo` e `Tratamentos`; CSV para o Excel em PT-BR (`;`, vírgula decimal, `utf-8-sig`); relatório em PDF com problemas, tratamentos, indicadores, ranking, evolução mensal (tabelas e gráficos) e uma amostra dos dados. |
| **Histórico** | Lista os processamentos salvos no SQLite com filtro por nome do arquivo e status (importado, tratado, exportado). |

## Prints

> **A capturar:** salvar as imagens em `docs/img/` com os nomes abaixo. Sugestão: importar `tests/fixtures/vendas_sujas.csv`, aplicar alguns tratamentos e mapear Valor, Data e Cliente antes de capturar.

| Tela | Arquivo | O que mostrar |
|---|---|---|
| Dashboard | `docs/img/dashboard.png` | Cards de totais e gráfico por dia (com 2 ou 3 processamentos no histórico) |
| Importar | `docs/img/importar.png` | Prévia da planilha de exemplo com os tipos detectados |
| Diagnóstico | `docs/img/diagnostico.png` | Cards de resumo e detalhes por coluna |
| Tratamento | `docs/img/tratamento.png` | Prévia de impacto de uma operação e a comparação antes e depois |
| Análises | `docs/img/analises.png` | Indicadores, ranking e evolução por mês |
| Relatórios | `docs/img/relatorios.png` | Os três botões de download |
| Histórico | `docs/img/historico.png` | Lista com filtros |
| Relatório PDF | `docs/img/relatorio-pdf.png` | Primeira página do PDF gerado |

![Dashboard](docs/img/dashboard.png)
![Importar](docs/img/importar.png)
![Diagnóstico](docs/img/diagnostico.png)
![Tratamento](docs/img/tratamento.png)
![Análises](docs/img/analises.png)
![Relatórios](docs/img/relatorios.png)
![Histórico](docs/img/historico.png)
![Relatório em PDF](docs/img/relatorio-pdf.png)

## Stack

| Tecnologia | Uso |
|---|---|
| Python 3.11+ | Linguagem |
| Streamlit | Interface, com navegação manual por `st.navigation` |
| Pandas e NumPy | Leitura, diagnóstico e tratamento |
| OpenPyXL | Leitura e escrita de XLSX |
| Plotly | Gráficos interativos |
| SQLite (`sqlite3`) | Histórico de processamentos |
| ReportLab | Relatório em PDF, com gráficos nativos |
| pytest, pypdf | Testes (o pypdf lê o texto dos PDFs gerados) |
| Ruff, pre-commit | Lint, formatação e bloqueio de commit direto na `main` |

## Como rodar

Requer Python 3.11 ou mais recente.

### Windows (Git Bash)

```bash
git clone <url-do-repositorio>
cd DataFlow
python -m venv .venv
source .venv/Scripts/activate
pip install -r requirements.txt
streamlit run app.py
```

### Linux

```bash
git clone <url-do-repositorio>
cd DataFlow
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

O navegador abre em `http://localhost:8501`. Para experimentar, importe as planilhas de exemplo em `tests/fixtures/`: `vendas_sujas.csv` (com problemas propositais) e `funcionarios.csv` (prova que o mapeamento é genérico).

O histórico fica em `data/dataflow.db`, criado automaticamente na primeira importação.

## Testes e qualidade

Com o ambiente ativado:

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
ruff format --check .
```

Para ativar os hooks de pré-commit (Ruff e bloqueio de commit direto na `main`):

```bash
pre-commit install
```

## Estrutura

```
DataFlow/
├── app.py              ponto de entrada: configuração da página e navegação
├── config.py           constantes (limites, formatos, chaves de estado)
├── views/              telas do Streamlit (só exibição)
├── services/           regras de negócio em Pandas, sem Streamlit
│   ├── leitura.py        CSV/XLSX, codificação e separador
│   ├── diagnostico.py    vazios, duplicatas, tipos, espaços, caixa
│   ├── limpeza.py        operações de tratamento, prévia e aplicação com log
│   ├── conversao.py      moeda, números e datas no formato brasileiro
│   ├── analise.py        indicadores a partir do mapeamento
│   ├── formatacao.py     números, R$ e meses em pt-BR
│   ├── exportacao.py     Excel e CSV
│   ├── relatorio_pdf.py  relatório em PDF
│   └── historico.py      registros do histórico (só metadados)
├── database/           conexão SQLite e consultas do histórico
├── utils/estado.py     único módulo que lê e grava o st.session_state
├── tests/              testes (pytest) e planilhas de exemplo
└── .streamlit/         limite de upload e tema
```

## Decisões técnicas

- **Leitura como texto.** O CSV é lido com `dtype=str`: nada é convertido por conta própria (um CEP `01310` continua `01310`, um `R$ 3.500,00` continua texto até o usuário mandar converter). O XLSX é lido só como valores, sem executar fórmulas ou macros, e o código trata colunas com tipos misturados.
- **Operações como dados, com replay a partir do original.** Cada tratamento é uma `Operacao` (tipo, colunas, parâmetros, descrição em PT-BR). A planilha original nunca é alterada; a tratada é sempre o resultado de aplicar a lista de operações sobre uma cópia dela. Desfazer é tirar a última operação e reaplicar as demais a partir do original, então não existe estado "meio desfeito". A mesma lista vira o log do Excel, do PDF e do histórico.
- **Prévia antes de alterar.** Toda operação passa por uma simulação que conta linhas e células afetadas e falhas de conversão. Nada muda sem confirmação, e valores que não convertem são contados e mostrados, nunca descartados em silêncio.
- **Mapeamento em vez de adivinhação.** O sistema não tenta descobrir se a planilha é de vendas ou de RH: o usuário diz qual coluna é valor, data e categoria, e os mesmos indicadores servem para qualquer caso.
- **Proteção contra injeção.** No Excel, textos que começam com `=`, `+`, `-` ou `@` são gravados como texto; no CSV, ganham um apóstrofo (sem estragar números negativos e telefones). No PDF, todo texto vindo do usuário (nome do arquivo, colunas, categorias, descrições) é escapado antes de entrar no ReportLab, que interpretaria tags como `<b>`.
- **Cache por conteúdo.** `st.cache_data` só em funções que recebem tudo por argumento, nunca em funções que leem o `session_state`. Assim um novo tratamento gera arquivos novos, sem resultado velho no cache; arquivos grandes usam `max_entries` para limitar memória.
- **Só metadados no banco (LGPD).** O histórico guarda nome do arquivo, data, contagens, status, nomes de colunas e descrições das operações; nenhum valor de célula. Até o valor digitado em "Preencher vazios" é tirado da descrição antes de salvar.
- **Camadas separadas.** `services/` não importa Streamlit e tem funções puras testadas com pytest; `views/` só exibe; erros viram mensagens amigáveis, com o detalhe técnico num painel recolhido.

## Limitações conhecidas

- Single-user e sem login; pensado para rodar localmente.
- O PDF usa a fonte Helvetica: caracteres fora do padrão Windows-1252 (emoji, alfabetos não latinos) aparecem como `?`.
- O PDF traz só uma amostra dos dados (20 linhas e 6 colunas); a planilha completa sai no Excel e no CSV.

## Roadmap

- Integração com APIs para importar e enviar dados.
- Conexão com bancos de dados externos.
- Processamento agendado de planilhas recorrentes.
- Comparação entre relatórios e versões de uma mesma planilha.
- Recursos de IA para sugerir tratamentos e mapeamentos.
- Multiusuário, com login e histórico por pessoa.

## Autoria

Desenvolvido pela **Tech Resolute**.
