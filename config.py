"""Constantes do DataFlow: limites, formatos aceitos e chaves de estado."""

from pathlib import Path

NOME_APP = "DataFlow"

# Importação
EXTENSOES_PERMITIDAS = (".csv", ".xlsx")
ENCODINGS_CSV = ("utf-8-sig", "utf-8", "latin-1")
SEPARADORES_CSV = (";", ",")
SEPARADOR_PADRAO = ";"
LIMITE_UPLOAD_MB = 50
LINHAS_PREVIA = 10

# Tipos mostrados na prévia
TIPO_NUMERO = "Número"
TIPO_DATA = "Data"
TIPO_TEXTO = "Texto"
TIPO_VAZIA = "Vazia"

# Diagnóstico
# Fração mínima dos textos preenchidos que precisa seguir o formato
# para a coluna "parecer" número ou data.
LIMIAR_TIPO = 0.8
# Formatos de data aceitos, cada um com o rótulo mostrado na tela.
FORMATOS_DATA = {"%d/%m/%Y": "dd/mm/aaaa", "%Y-%m-%d": "aaaa-mm-dd"}
# Número no formato brasileiro: R$ opcional (colado ou com espaço), um sinal
# antes ou depois do R$, milhar com "." em grupos de 3 e decimal com ",".
_NUMERO_BR = r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"
PADRAO_NUMERO_BR = rf"(?:-\s*)?(?:R\$\s*)?{_NUMERO_BR}|R\$\s*-\s*{_NUMERO_BR}"
# Espaço no início, no fim ou repetido no meio do texto.
PADRAO_ESPACOS_EXTRAS = r"^\s|\s$|\s{2,}"
COLUNA_LINHA_PLANILHA = "Linha na planilha"
# Linha do Excel = índice + 1 (começa em 1) + 1 (cabeçalho).
DESLOCAMENTO_LINHA_PLANILHA = 2
MAX_EXEMPLOS = 5

# Conversão
# Texto só com dígitos que começa com zero, como códigos e CEPs ("00123").
PADRAO_ZEROS_ESQUERDA = r"-?0\d+"

# Tratamento
OP_APARAR_ESPACOS = "aparar_espacos"
OP_PADRONIZAR_CAIXA = "padronizar_caixa"
OP_CONVERTER_NUMERO = "converter_numero"
OP_CONVERTER_DATA = "converter_data"
OP_PREENCHER_VAZIOS = "preencher_vazios"
OP_REMOVER_LINHAS_VAZIAS = "remover_linhas_vazias"
OP_REMOVER_DUPLICATAS = "remover_duplicatas"
# Na ordem recomendada de uso (duplicatas por último).
NOMES_OPERACOES = {
    OP_APARAR_ESPACOS: "Aparar espaços extras",
    OP_PADRONIZAR_CAIXA: "Padronizar maiúsculas e minúsculas",
    OP_CONVERTER_NUMERO: "Converter para número",
    OP_CONVERTER_DATA: "Converter para data",
    OP_PREENCHER_VAZIOS: "Preencher células vazias",
    OP_REMOVER_LINHAS_VAZIAS: "Remover linhas totalmente vazias",
    OP_REMOVER_DUPLICATAS: "Remover linhas duplicadas",
}
CAIXA_TITULO = "titulo"
CAIXA_MAIUSCULAS = "maiusculas"
CAIXA_MINUSCULAS = "minusculas"
CAIXAS = {
    CAIXA_TITULO: "Primeira Letra Maiúscula",
    CAIXA_MAIUSCULAS: "TUDO MAIÚSCULO",
    CAIXA_MINUSCULAS: "tudo minúsculo",
}
# Ficam em minúsculo no modo título, exceto quando são a primeira palavra.
PARTICULAS_MINUSCULAS = ("da", "de", "do", "das", "dos", "e")
LINHAS_COMPARACAO = 20
# Data e hora mostradas na tela (ex.: 14/12/2026 17:50).
FORMATO_DATA_HORA = "%d/%m/%Y %H:%M"

# Análises
# Categorias mostradas no ranking; as demais são somadas em ROTULO_OUTROS.
TOP_N_RANKING = 5
ROTULO_OUTROS = "Outros"
# Usado quando a planilha já tem uma categoria chamada ROTULO_OUTROS.
ROTULO_OUTROS_ALTERNATIVO = "Outros (demais)"
ROTULO_SEM_CATEGORIA = "(Sem categoria)"
RANKING_POR_SOMA = "soma"
RANKING_POR_CONTAGEM = "contagem"
MESES_ABREV = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
# Decimal "," e milhar "." nos gráficos Plotly.
SEPARADORES_PLOTLY = ",."
# Mostrado no lugar do gráfico de evolução quando só há um mês (tela e PDF).
TEXTO_MES_UNICO = (
    "Todos os registros são de {mes}. A evolução por mês aparece quando houver mais de um mês."
)
# Chaves do dicionário de mapeamento de colunas.
MAP_VALOR = "valor"
MAP_DATA = "data"
MAP_CATEGORIAS = "categorias"
MAP_DINHEIRO = "dinheiro"

# Exportação
ABA_DADOS = "Dados"
ABA_RESUMO = "Resumo"
ABA_TRATAMENTOS = "Tratamentos"
FORMATO_INTEIRO_EXCEL = "#,##0"
FORMATO_NUMERO_EXCEL = "#,##0.00"
FORMATO_MOEDA_EXCEL = '"R$" #,##0.00'
FORMATO_DATA_EXCEL = "dd/mm/yyyy"
FORMATO_DATA_HORA_EXCEL = "dd/mm/yyyy hh:mm"
# Linhas de dados que cabem numa aba do Excel (1.048.576 menos o cabeçalho).
LIMITE_LINHAS_EXCEL = 1_048_575
LARGURA_MIN_COLUNA = 8
LARGURA_MAX_COLUNA = 50
# Planilhas grandes: a largura é medida só nas primeiras linhas.
LINHAS_AMOSTRA_LARGURA = 1000
FORMATO_DATA_CSV = "%d/%m/%Y"
DECIMAL_CSV = ","
ENCODING_EXPORTACAO = "utf-8-sig"
# Textos que o Excel interpretaria como fórmula.
PREFIXOS_FORMULA_EXCEL = ("=", "+", "-", "@")
# No CSV, estes sempre ganham apóstrofo; "+" e "-" só quando não parecem número.
PREFIXOS_FORMULA_CSV = ("=", "@", "\t", "\r", "\n")
PREFIXOS_SINAL_CSV = ("+", "-")
# Texto com sinal que é só número, dinheiro ou telefone (ex.: "-5", "-R$ 1.200,00").
PADRAO_SINAL_SEGURO_CSV = r"[+-][\d\s.,()R$-]*"
PREFIXO_PROTECAO_CSV = "'"
TEXTO_SEM_TRATAMENTO = "Nenhum tratamento aplicado"
SUFIXO_TRATADO = "_tratado"
NOME_PADRAO_EXPORTACAO = "planilha"
# Arquivos gerados guardados no cache da tela Relatórios (limita a memória).
MAX_ENTRADAS_CACHE_EXPORTACAO = 2
# Caracteres proibidos em nome de arquivo (Windows) e de controle.
PADRAO_CARACTERES_INVALIDOS = r'[<>:"/\\|?*\x00-\x1f]'

# Relatório em PDF
# O PDF é um resumo: da planilha só entra uma amostra pequena.
LINHAS_AMOSTRA_PDF = 20
MAX_COLUNAS_AMOSTRA_PDF = 6
# Só as células da amostra são cortadas; os demais textos aparecem inteiros.
MAX_CARACTERES_CELULA_PDF = 40
# Rótulos dos gráficos (não quebram linha); a tabela ao lado mostra o nome inteiro.
MAX_CARACTERES_ROTULO_GRAFICO = 25
MAX_MESES_PDF = 24
# Helvetica (fonte padrão do PDF) só tem os caracteres do cp1252; o resto vira "?".
ENCODING_FONTE_PDF = "cp1252"
FONTE_PDF = "Helvetica"
FONTE_PDF_NEGRITO = "Helvetica-Bold"
MARGEM_PDF_CM = 1.8
COR_DESTAQUE_PDF = "#1F4E79"
COR_CABECALHO_TABELA_PDF = "#DCE6F1"
COR_GRADE_PDF = "#B7C4D1"
TEXTO_SEM_NOME_ARQUIVO = "(sem nome)"

# Histórico (SQLite)
# Relativo à pasta do projeto, para funcionar de qualquer diretório.
CAMINHO_BANCO = Path(__file__).parent / "data" / "dataflow.db"
# Sobe quando a estrutura da tabela mudar (gravada em PRAGMA user_version).
VERSAO_ESQUEMA = 1
STATUS_IMPORTADO = "importado"
STATUS_TRATADO = "tratado"
STATUS_EXPORTADO = "exportado"
NOMES_STATUS = {
    STATUS_IMPORTADO: "Importado",
    STATUS_TRATADO: "Tratado",
    STATUS_EXPORTADO: "Exportado",
}
# Texto ISO: ordena certo no banco (ex.: 2026-12-14T17:50:03).
FORMATO_DATA_HORA_BANCO = "%Y-%m-%dT%H:%M:%S"
FORMATO_DIA_GRAFICO = "%d/%m"
QTD_ULTIMOS_DASHBOARD = 5

# Chaves do st.session_state (usadas só em utils/estado.py)
CHAVE_DF_ORIGINAL = "df_original"
CHAVE_DF_TRATADO = "df_tratado"
CHAVE_NOME_ARQUIVO = "nome_arquivo"
CHAVE_OPERACOES = "operacoes_aplicadas"
CHAVE_MAPEAMENTO = "mapeamento"
CHAVE_LOG_TRATAMENTOS = "log_tratamentos"
CHAVE_DIAGNOSTICO = "diagnostico_original"
CHAVE_ID_PROCESSAMENTO = "id_processamento"
CHAVE_EXPORTADO = "exportado"
# Fora de CHAVES_ESTADO: o aviso precisa sobreviver a uma nova importação.
CHAVE_AVISO_BANCO = "aviso_banco"
# Zeradas a cada importação.
CHAVES_ESTADO = (
    CHAVE_DF_ORIGINAL,
    CHAVE_DF_TRATADO,
    CHAVE_NOME_ARQUIVO,
    CHAVE_OPERACOES,
    CHAVE_MAPEAMENTO,
    CHAVE_LOG_TRATAMENTOS,
    CHAVE_DIAGNOSTICO,
    CHAVE_ID_PROCESSAMENTO,
    CHAVE_EXPORTADO,
)
