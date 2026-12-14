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
