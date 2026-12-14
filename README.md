# DataFlow

Sistema web em Python para importar, diagnosticar, tratar, analisar e exportar planilhas (CSV e XLSX). Projeto de portfólio da Tech Resolute.

> Em desenvolvimento. Etapa atual: importação de planilhas.

## O que já funciona

- Upload de arquivos `.csv` e `.xlsx` (até 50 MB).
- CSV: detecção automática de codificação (`utf-8-sig`, `utf-8`, `latin-1`) e separador (`;` ou `,`). Todas as células são lidas como texto, sem conversões.
- XLSX: escolha da aba quando houver mais de uma; leitura só dos valores (fórmulas e macros nunca são executadas).
- Prévia com nome do arquivo, número de linhas e colunas, tipo detectado de cada coluna e as primeiras linhas.

## Como rodar

Requer Python 3.11 ou mais recente.

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements-dev.txt
streamlit run app.py
```

## Testes e qualidade

```bash
pytest
ruff check .
ruff format --check .
```

Para ativar os hooks de pré-commit (ruff e bloqueio de commit direto na `main`):

```bash
pre-commit install
```

## Estrutura

```
app.py          ponto de entrada e navegação
config.py       constantes
views/          telas do Streamlit
services/       regras de negócio (sem Streamlit)
utils/          estado da sessão
tests/          testes e planilha de exemplo
```
