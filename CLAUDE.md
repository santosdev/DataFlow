# DataFlow

Sistema web em Python para importar, diagnosticar, tratar, analisar e exportar planilhas (CSV e XLSX). Projeto de portfólio da Tech Resolute.

Este arquivo é o contexto fixo do projeto. Leia inteiro antes de qualquer tarefa.

---

## 1. Regras de trabalho (obrigatórias)

1. **Uma etapa por vez.** Trabalhe só na etapa pedida (ver seção 8). Não adiante funcionalidades de etapas futuras.
2. **Git é do Davi.** Siga a seção 1.1 sem exceção. Ao terminar cada tarefa, entregue:
   - lista de arquivos criados/alterados;
   - como testar manualmente;
   - sugestão de mensagem de commit no padrão Conventional Commits em PT-BR (ex.: `feat: adiciona importação de CSV e XLSX`), **sem** linha `Co-Authored-By`, sem "Generated with Claude Code" e sem qualquer menção ao Claude;
   - um lembrete: "Faça o commit desta etapa antes de seguir."
3. **Antes de codar uma etapa**, mostre um plano curto (arquivos e funções) e espere aprovação.
4. **`services/` nunca importa `streamlit`.** Toda regra de negócio fica em funções puras com Pandas, testáveis com pytest.
5. **Nunca alterar dados silenciosamente.** Todo tratamento passa por prévia e confirmação do usuário, e é aplicado sobre uma cópia.
6. **Testes:** toda função pública de `services/` tem teste em `tests/`. Rode `pytest` ao fim de cada etapa e mostre o resultado.
7. **Não use travessão** (caractere U+2014) em textos da interface, docstrings, README ou mensagens. Use vírgula, dois pontos ou parênteses.
8. Se algo neste documento estiver ambíguo, pergunte em vez de supor.
9. **Não instale dependências novas** sem pedir. Se precisar de uma, explique o motivo e espere aprovação.
10. **Nunca apague ou enfraqueça um teste** para ele passar. Se um teste parece errado, avise.

### 1.1. Git e GitHub (regras absolutas)

O Claude **nunca** deve aparecer como autor, coautor ou colaborador no GitHub. Por isso:

| Proibido para o Claude | Motivo |
|---|---|
| `git commit`, `git push`, `git merge`, `git rebase` | Quem versiona é o Davi |
| Criar, trocar ou apagar branch (`git branch`, `git checkout`, `git switch`) | Quem gerencia branches é o Davi |
| `git reset --hard`, `git clean`, `git stash` | Podem apagar trabalho |
| `gh pr create` ou qualquer ação no GitHub | Nada sai da máquina pelo Claude |
| Alterar `git config` | Identidade do commit é do Davi |
| Escrever `Co-Authored-By` ou mencionar o Claude em mensagens de commit/PR | Evita aparecer como colaborador |

Permitido: `git status`, `git diff`, `git log`, `git symbolic-ref --short HEAD` (só leitura).

**Fluxo por branch:**
1. No início de toda tarefa, rode `git symbolic-ref --short HEAD`.
2. Se a branch for `main` (ou `master`), **pare antes de alterar qualquer arquivo** e avise: "Você está na main. Crie uma branch antes, sugestão: `git switch -c <nome>`". Só continue depois que o Davi confirmar a troca.
3. Se a branch atual não tiver relação com a tarefa pedida, avise também.
4. Padrão de nomes que você deve sugerir:

| Prefixo | Uso | Exemplo |
|---|---|---|
| `feat/` | Funcionalidade nova | `feat/etapa-1-importacao` |
| `fix/` | Correção de bug | `fix/leitura-csv-latin1` |
| `refactor/` | Melhoria sem mudar comportamento | `refactor/services-leitura` |
| `test/` | Só testes | `test/conversao-moeda` |
| `docs/` | Só documentação | `docs/readme-inicial` |
| `chore/` | Configuração, dependências | `chore/config-ruff` |

5. Uma branch por etapa (ou por correção). O Davi abre o PR e faz o merge na `main`.

---

## 2. Stack

| Tecnologia | Uso | Etapa |
|---|---|---|
| Python 3.11+ | Linguagem principal | 1 |
| Streamlit (versão recente, com `st.navigation`) | Interface | 1 |
| Pandas | Leitura e tratamento | 1 |
| NumPy | Cálculos auxiliares | 2 |
| OpenPyXL | Leitura e escrita de XLSX | 1 |
| Plotly | Gráficos interativos na interface | 4 |
| SQLite (`sqlite3` da stdlib) | Histórico de processamentos | 6 |
| ReportLab | Geração de PDF | 7 |
| pytest | Testes | 1 |

Ambiente: `venv` na raiz (`.venv/`), dependências fixadas em `requirements.txt`.

---

## 3. Estrutura de pastas

```
DataFlow/
├── app.py                  # ponto de entrada: config da página + st.navigation
├── CLAUDE.md
├── README.md
├── config.py               # constantes (limites, encodings, separadores, chaves de estado)
├── requirements.txt        # dependências do app, versões fixadas
├── requirements-dev.txt    # pytest, ruff, pre-commit
├── pyproject.toml          # configuração do ruff e do pytest
├── .pre-commit-config.yaml # ruff + bloqueio de commit direto na main
├── .gitignore              # .venv/, __pycache__/, data/, *.db, .pytest_cache/, .env
├── .claude/
│   └── settings.json       # permissões do Claude Code (criado pelo Davi, não editar)
├── .streamlit/
│   └── config.toml         # maxUploadSize, tema
│
├── views/                  # telas (NÃO usar pasta "pages/", a navegação é manual)
│   ├── dashboard.py
│   ├── importar.py
│   ├── diagnostico.py
│   ├── tratamento.py
│   ├── analises.py
│   ├── relatorios.py
│   └── historico.py
│
├── services/               # regras de negócio, sem streamlit
│   ├── leitura.py          # leitura de CSV/XLSX, detecção de encoding e separador
│   ├── diagnostico.py      # vazios, duplicatas, tipos inconsistentes
│   ├── limpeza.py          # operações de tratamento + aplicação com log
│   ├── conversao.py        # moeda BR, números BR, datas BR
│   ├── analise.py          # indicadores a partir do mapeamento de colunas
│   ├── formatacao.py       # números, R$ e meses no formato pt-BR para exibição
│   └── exportacao.py       # Excel, CSV e (etapa 7) PDF
│
├── database/
│   └── conexao.py          # conexão SQLite e funções do histórico
│
├── utils/
│   └── estado.py           # helpers de st.session_state (único lugar que mexe nisso)
│
├── assets/
│   └── logo.png
│
├── data/                   # arquivos de trabalho e banco local (no .gitignore)
│
└── tests/
    ├── fixtures/
    │   ├── vendas_sujas.csv  # planilha de exemplo com problemas reais
    │   └── funcionarios.csv  # segunda planilha, prova que o mapeamento é genérico
    ├── test_leitura.py
    ├── test_conversao.py
    ├── test_diagnostico.py
    ├── test_limpeza.py
    ├── test_analise.py
    └── test_formatacao.py
```

---

## 4. Decisões de arquitetura

### 4.1. Navegação
`app.py` usa `st.navigation` + `st.Page` apontando para os arquivos em `views/`, com títulos em PT-BR e ícones. Menu lateral com: Dashboard, Importar, Diagnóstico, Tratamento, Análises, Relatórios, Histórico.

### 4.2. Estado da sessão
O Streamlit reexecuta o script a cada interação, então o fluxo depende de `st.session_state`. Todas as chaves são lidas e escritas por funções em `utils/estado.py`:

| Chave | Conteúdo |
|---|---|
| `df_original` | DataFrame como foi importado (nunca é alterado) |
| `df_tratado` | DataFrame após os tratamentos confirmados |
| `nome_arquivo` | Nome do arquivo importado |
| `operacoes_aplicadas` | Lista de operações já confirmadas (log) |
| `mapeamento` | Dict com o papel de cada coluna (valor, data, categoria) |

Telas que dependem de um arquivo importado mostram um aviso amigável com link para "Importar" quando não houver dados.

### 4.3. Modelo de tratamento
Cada tratamento é uma operação descrita como dado, não um código solto:

```python
@dataclass
class Operacao:
    tipo: str            # ex.: "remover_duplicatas", "preencher_vazios", "converter_data"
    colunas: list[str]
    parametros: dict
    descricao: str       # texto legível em PT-BR para a interface e o relatório
```

- `simular(df, operacao) -> ResumoImpacto` calcula quantas linhas/células seriam afetadas sem alterar nada.
- `aplicar(df, operacoes) -> tuple[pd.DataFrame, list[dict]]` aplica em cópia e devolve o log.
- O log alimenta a seção "Tratamentos realizados" do relatório e o histórico.

### 4.4. Duplicidade
Duplicata é **linha inteira idêntica** (padrão) ou **linhas iguais nas colunas-chave escolhidas pelo usuário**. Um cliente que aparece várias vezes numa planilha de vendas NÃO é duplicata por si só.

### 4.5. Indicadores
O sistema **não tenta adivinhar** o tipo da planilha. O usuário mapeia as colunas:

| Papel | Exemplo | Obrigatório |
|---|---|---|
| Valor (numérico) | Valor, Salário | Sim, para indicadores de soma/média |
| Data | Data da venda | Não |
| Categoria (1 ou mais) | Produto, Cliente, Departamento | Não |

Indicadores genéricos a partir do mapeamento: total, quantidade de registros, média, maior e menor valor, ranking por categoria (por soma e por contagem), evolução por mês. Isso cobre vendas, funcionários e outros casos sem código específico.

### 4.6. Planilhas brasileiras (prioridade real do tratamento)
- **CSV:** tentar encodings `utf-8-sig`, `utf-8`, `latin-1` nessa ordem; detectar separador (`;` ou `,`) automaticamente.
- **XLSX com várias abas:** deixar o usuário escolher a aba.
- **Moeda/números:** `"R$ 3.500,00"` vira `3500.0`; `"1.234,5"` vira `1234.5`. Função em `services/conversao.py` com testes cobrindo casos com e sem `R$`, espaços, negativos e células vazias.
- **Datas:** `dd/mm/aaaa` com `dayfirst=True`. Valores que falharem na conversão são contados e mostrados, nunca descartados em silêncio.
- **Exportação CSV:** separador `;` e encoding `utf-8-sig` para abrir certo no Excel em PT-BR.

### 4.7. Segurança (MVP)
- Aceitar só `.csv` e `.xlsx` (validar extensão e conseguir ler de fato).
- Limite de upload de 50 MB em `.streamlit/config.toml` (`server.maxUploadSize = 50`).
- Nunca executar fórmulas ou macros; ler XLSX só como dados.
- Erros de leitura viram mensagem amigável na tela, com detalhe técnico num `st.expander`.
- O banco guarda só metadados do processamento, não o conteúdo das planilhas.
- MVP é single-user, sem login.

---

## 5. Padrões de código

- Nomes de funções, variáveis e arquivos em português, sem acento, `snake_case`.
- Type hints em todas as funções de `services/` e `database/`.
- Docstrings curtas em PT-BR.
- Textos da interface em PT-BR, tom simples (o usuário não é técnico).
- Funções pequenas; nada de lógica de Pandas dentro de `views/` além de exibir.
- `st.cache_data` é permitido quando todos os dados que mudam entram como argumento da função cacheada (a chave do cache é o conteúdo). Proibido: cachear uma função que lê `st.session_state` por dentro. Use `max_entries` quando o resultado for grande.

### 5.1. Boas práticas

| Prática | Como aplicar aqui |
|---|---|
| Sem números/strings mágicos | Limites, encodings, separadores e chaves do `session_state` ficam em `config.py` |
| Lint e formatação | `ruff check .` e `ruff format .` antes de entregar qualquer tarefa; zero avisos |
| Erros explícitos | `services/` lança exceções próprias (ex.: `ErroLeitura`, `ErroConversao`); `views/` captura e mostra mensagem amigável. Nunca `except:` vazio nem `except Exception: pass` |
| Logs, não prints | Usar o módulo `logging`; nada de `print` no código final |
| Funções puras | Funções de `services/` recebem DataFrame e devolvem um novo; nunca alteram o argumento (`inplace=True` proibido) |
| Responsabilidade única | Cada função faz uma coisa; se passou de ~40 linhas, provavelmente dá pra dividir |
| YAGNI | Não criar abstração, classe ou parâmetro "pra quando precisar". Só o que a etapa pede |
| Testes independentes | Cada teste monta os próprios dados (fixtures do pytest); nenhum depende da ordem de execução |
| Segredos | Nada de senha, token ou caminho pessoal no código. Se um dia precisar, `.env` (no `.gitignore`) |
| Dependências | Versões fixadas; dependência de desenvolvimento vai em `requirements-dev.txt` |
| Commits pequenos | Sugira mensagens que descrevam uma mudança só; se a tarefa ficou grande, sugira dividir em mais de um commit |

---

## 6. Planilha de exemplo (`tests/fixtures/vendas_sujas.csv`)

Criada na etapa 1. Colunas: `Cliente;Produto;Valor;Data`. Uns 30 registros, separador `;`, com problemas propositais:
- 2 linhas inteiramente duplicadas;
- valores no formato `R$ 3.500,00`, `80`, `150,5` e alguns vazios;
- datas misturando `10/12/2026`, `2026-12-11` e uma inválida (`31/02/2026`);
- espaços extras em nomes (`" Maria "`) e variação de caixa (`joão` / `João`).

---

## 7. Fora do escopo da 1.0

Login e multiusuário, integração com APIs, conexão com bancos externos, agendamento automático, IA, comparação entre versões de planilha, planos de assinatura, deploy.

---

## 8. Etapas e critérios de aceite

### Etapa 1: Esqueleto + importação
- Estrutura de pastas, `requirements.txt`, `requirements-dev.txt`, `pyproject.toml` (ruff + pytest), `.pre-commit-config.yaml` (ruff + hook `no-commit-to-branch` bloqueando `main`), `.gitignore`, `config.py`, `config.toml`, `README.md` básico.
- `app.py` com navegação; as 6 telas existem (as que não são desta etapa mostram "Em construção").
- Tela Importar: upload de CSV/XLSX, escolha de aba (XLSX), prévia com nome do arquivo, nº de linhas, nº de colunas, tipo detectado de cada coluna e as primeiras linhas.
- Dados guardados em `df_original` via `utils/estado.py`.
- Planilha de exemplo criada em `tests/fixtures/`.
- **Aceite:** `streamlit run app.py` abre sem erro; a planilha de exemplo importa certo (acentos ok, separador `;` detectado); arquivo inválido mostra erro amigável; `pytest` passa; `ruff check .` sem avisos.

### Etapa 2: Diagnóstico (só leitura)
- Vazios por coluna (quantidade e %), duplicatas (linha inteira e por colunas-chave), colunas de texto que parecem número ou data, espaços extras, variação de caixa.
- Resumo em cards (`st.metric`) + detalhes por coluna.
- **Aceite:** nada é alterado; os problemas da planilha de exemplo aparecem todos; testes passam.

### Etapa 3: Tratamento com revisão
- Usuário escolhe operações (remover duplicatas, remover linhas vazias, preencher vazios, aparar espaços, padronizar caixa, converter moeda/número, converter data).
- Para cada operação: prévia de impacto antes de confirmar.
- Confirmar aplica em cópia e gera `df_tratado` + log. Botão para voltar ao original.
- **Aceite:** comparação antes/depois visível; desfazer funciona; log legível; testes passam.

### Etapa 4: Mapeamento + análises
- Tela de mapeamento de colunas (seção 4.5).
- Cards de indicadores e gráficos Plotly (barras por categoria, linha por mês).
- **Aceite:** funciona com a planilha de vendas e com uma planilha de funcionários de teste sem mudar código; testes de `analise.py` passam.

### Etapa 5: Exportação Excel e CSV
- Excel com abas: `Dados`, `Resumo` (indicadores), `Tratamentos` (log).
- CSV conforme seção 4.6.
- **Aceite:** arquivos abrem certo no Excel; download pelo `st.download_button`.

### Etapa 6: Histórico + Dashboard
- Tabela `processamentos`: `id`, `nome_arquivo`, `data_hora`, `qtd_registros`, `qtd_problemas`, `qtd_corrigidos`, `status`, `resumo_json`.
- Registro salvo ao concluir tratamento/exportação.
- Tela Histórico lista e filtra; Dashboard mostra totais e últimas importações a partir do banco.
- **Aceite:** dados persistem entre reinícios do app; testes do `database/` usando banco temporário.

### Etapa 7: PDF + acabamento
- PDF com ReportLab: nome do arquivo, data, nº de registros, problemas, tratamentos, indicadores e tabelas. Gráficos no PDF são opcionais (exportar Plotly como imagem exige `kaleido`; avaliar antes).
- README completo (o que é, prints, como rodar, estrutura, decisões).
- Revisão geral dos testes.
- **Aceite:** PDF legível e profissional; projeto roda do zero seguindo o README.
