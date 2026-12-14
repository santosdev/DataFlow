"""Constantes do DataFlow: limites, formatos aceitos e chaves de estado."""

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

# Chaves do st.session_state (usadas só em utils/estado.py)
CHAVE_DF_ORIGINAL = "df_original"
CHAVE_DF_TRATADO = "df_tratado"
CHAVE_NOME_ARQUIVO = "nome_arquivo"
CHAVE_OPERACOES = "operacoes_aplicadas"
CHAVE_MAPEAMENTO = "mapeamento"
CHAVES_ESTADO = (
    CHAVE_DF_ORIGINAL,
    CHAVE_DF_TRATADO,
    CHAVE_NOME_ARQUIVO,
    CHAVE_OPERACOES,
    CHAVE_MAPEAMENTO,
)
