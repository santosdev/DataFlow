"""Tratamento da planilha: operações descritas como dado, com prévia e log."""

from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import datetime

import pandas as pd

from config import (
    CAIXA_MAIUSCULAS,
    CAIXA_MINUSCULAS,
    CAIXA_TITULO,
    CAIXAS,
    COLUNA_LINHA_PLANILHA,
    DESLOCAMENTO_LINHA_PLANILHA,
    MAX_EXEMPLOS,
    NOMES_OPERACOES,
    OP_APARAR_ESPACOS,
    OP_CONVERTER_DATA,
    OP_CONVERTER_NUMERO,
    OP_PADRONIZAR_CAIXA,
    OP_PREENCHER_VAZIOS,
    OP_REMOVER_DUPLICATAS,
    OP_REMOVER_LINHAS_VAZIAS,
    PARTICULAS_MINUSCULAS,
)
from services.conversao import (
    converter_data_br,
    converter_numero_br,
    marcar_zeros_esquerda,
    somente_texto,
)

OPERACOES_DE_LINHA = (OP_REMOVER_DUPLICATAS, OP_REMOVER_LINHAS_VAZIAS)
OPERACOES_DE_CONVERSAO = (OP_CONVERTER_NUMERO, OP_CONVERTER_DATA)
# Partícula com uma palavra antes, já em modo título (ex.: "João Da"); nunca a 1ª palavra,
# mesmo com espaço no início do texto.
_PADRAO_PARTICULAS = rf"(?<=\S\s)(?:{'|'.join(p.title() for p in PARTICULAS_MINUSCULAS)})(?=\s|$)"


class ErroTratamento(Exception):
    """Operação inválida, com mensagem pronta para mostrar ao usuário."""


@dataclass
class Operacao:
    """Um tratamento descrito como dado (seção 4.3 do CLAUDE.md)."""

    tipo: str
    colunas: list[str]
    parametros: dict
    descricao: str
    # Preenchida ao confirmar; fica guardada para o recálculo não mudar o horário.
    data_hora: datetime | None = None


@dataclass
class ResumoImpacto:
    """Quanto uma operação mudaria a planilha, calculado sem alterar nada."""

    linhas_removidas: int = 0
    celulas_alteradas: int = 0
    celulas_viram_vazias: int = 0
    falhas_conversao: pd.DataFrame = field(default_factory=pd.DataFrame)
    qtd_zeros_esquerda: int = 0
    exemplos_zeros: list[str] = field(default_factory=list)
    avisos: list[str] = field(default_factory=list)


def criar_operacao(tipo: str, colunas: list[str], parametros: dict | None = None) -> Operacao:
    """Monta a Operacao com uma descrição legível em PT-BR."""
    if tipo not in NOMES_OPERACOES:
        raise ErroTratamento(f"Tratamento desconhecido: {tipo}.")
    parametros = dict(parametros or {})
    descricao = NOMES_OPERACOES[tipo]
    if colunas:
        descricao += " em " + ", ".join(colunas)
    elif tipo == OP_REMOVER_DUPLICATAS:
        descricao += " (linha inteira)"
    if tipo == OP_PREENCHER_VAZIOS:
        descricao += f' com "{parametros.get("valor", "")}"'
    if tipo == OP_PADRONIZAR_CAIXA:
        descricao += f" ({CAIXAS.get(parametros.get('caixa'), '?')})"
    return Operacao(tipo=tipo, colunas=list(colunas), parametros=parametros, descricao=descricao)


def confirmar_operacao(operacao: Operacao) -> Operacao:
    """Devolve uma cópia da operação com a data e hora da confirmação."""
    return replace(operacao, data_hora=datetime.now())


# Operações (cada uma recebe um DataFrame e devolve outro, sem alterar o argumento)


def _aplicar_no_texto(
    df: pd.DataFrame, colunas: list[str], funcao: Callable[[pd.Series], pd.Series]
) -> pd.DataFrame:
    """Aplica a função só nos valores str das colunas; números e datas ficam iguais."""
    novo = df.copy()
    for coluna in colunas:
        texto = somente_texto(df[coluna])
        if texto.empty:
            continue
        serie = novo[coluna].copy()
        serie.loc[texto.index] = funcao(texto)
        novo[coluna] = serie
    return novo


def _aparar(texto: pd.Series) -> pd.Series:
    """Tira espaços das pontas, junta espaços repetidos e troca "" por vazio de verdade."""
    aparado = texto.str.strip().str.replace(r"\s{2,}", " ", regex=True)
    return aparado.mask(aparado == "", pd.NA)


def _caixa_titulo(texto: pd.Series) -> pd.Series:
    """Primeira letra maiúscula, com partículas (da, de, e...) em minúsculo no meio."""
    titulo = texto.str.title()
    return titulo.str.replace(_PADRAO_PARTICULAS, lambda m: m.group(0).lower(), regex=True)


_FUNCOES_CAIXA: dict[str, Callable[[pd.Series], pd.Series]] = {
    CAIXA_TITULO: _caixa_titulo,
    CAIXA_MAIUSCULAS: lambda texto: texto.str.upper(),
    CAIXA_MINUSCULAS: lambda texto: texto.str.lower(),
}


def _aparar_espacos(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    return _aplicar_no_texto(df, operacao.colunas, _aparar)


def _padronizar_caixa(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    caixa = operacao.parametros.get("caixa")
    if caixa not in _FUNCOES_CAIXA:
        raise ErroTratamento("Escolha como padronizar as maiúsculas e minúsculas.")
    return _aplicar_no_texto(df, operacao.colunas, _FUNCOES_CAIXA[caixa])


def _converter_colunas(
    df: pd.DataFrame, colunas: list[str], conversor: Callable[[pd.Series], pd.Series]
) -> pd.DataFrame:
    novo = df.copy()
    for coluna in colunas:
        novo[coluna] = conversor(df[coluna])
    return novo


def _converter_numero(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    return _converter_colunas(df, operacao.colunas, converter_numero_br)


def _converter_data(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    return _converter_colunas(df, operacao.colunas, converter_data_br)


def _valor_para_coluna(serie: pd.Series, valor: object) -> object:
    """Valida o valor de preenchimento contra o tipo da coluna e devolve o valor convertido."""
    if isinstance(valor, str) and not valor.strip():
        raise ErroTratamento("Informe o valor para preencher as células vazias.")
    if pd.api.types.is_numeric_dtype(serie) and not pd.api.types.is_bool_dtype(serie):
        convertido = converter_numero_br(pd.Series([valor], dtype=object)).iloc[0]
        tipo_esperado = "um número (ex.: 0 ou 1.234,56)"
    elif pd.api.types.is_datetime64_any_dtype(serie):
        convertido = converter_data_br(pd.Series([valor], dtype=object)).iloc[0]
        tipo_esperado = "uma data válida (ex.: 31/12/2026)"
    else:
        return valor
    if pd.isna(convertido):
        raise ErroTratamento(
            f'A coluna "{serie.name}" guarda valores de outro tipo: '
            f'"{valor}" não serve. Informe {tipo_esperado}.'
        )
    return convertido


def _preencher_vazios(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    valor = operacao.parametros.get("valor", "")
    novo = df.copy()
    for coluna in operacao.colunas:
        novo[coluna] = df[coluna].fillna(_valor_para_coluna(df[coluna], valor))
    return novo


def _remover_linhas_vazias(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    return df.dropna(how="all")


def _remover_duplicatas(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    return df.drop_duplicates(subset=operacao.colunas or None, keep="first")


_EXECUTORES: dict[str, Callable[[pd.DataFrame, Operacao], pd.DataFrame]] = {
    OP_APARAR_ESPACOS: _aparar_espacos,
    OP_PADRONIZAR_CAIXA: _padronizar_caixa,
    OP_CONVERTER_NUMERO: _converter_numero,
    OP_CONVERTER_DATA: _converter_data,
    OP_PREENCHER_VAZIOS: _preencher_vazios,
    OP_REMOVER_LINHAS_VAZIAS: _remover_linhas_vazias,
    OP_REMOVER_DUPLICATAS: _remover_duplicatas,
}


def _validar(df: pd.DataFrame, operacao: Operacao) -> None:
    if operacao.tipo not in _EXECUTORES:
        raise ErroTratamento(f"Tratamento desconhecido: {operacao.tipo}.")
    faltando = [coluna for coluna in operacao.colunas if coluna not in df.columns]
    if faltando:
        raise ErroTratamento(f"Coluna não encontrada na planilha: {', '.join(faltando)}.")
    if operacao.tipo not in OPERACOES_DE_LINHA and not operacao.colunas:
        raise ErroTratamento("Escolha pelo menos uma coluna.")


def _executar(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    _validar(df, operacao)
    return _EXECUTORES[operacao.tipo](df, operacao)


# Prévia e aplicação


def _celulas_mudadas(antes: pd.DataFrame, depois: pd.DataFrame) -> pd.DataFrame:
    """Marca as células que mudaram, tratando vazio igual a vazio."""
    iguais = antes.astype(object) == depois.astype(object)
    return ~(iguais | (antes.isna() & depois.isna()))


def _tabela_falhas(antes: pd.DataFrame, depois: pd.DataFrame) -> pd.DataFrame:
    """Lista as células preenchidas que a conversão não reconheceu (ficariam vazias)."""
    falhou = (antes.notna() & depois.isna()).stack()
    falhou = falhou[falhou]
    valores = antes.astype(object).stack().loc[falhou.index]
    return pd.DataFrame(
        {
            COLUNA_LINHA_PLANILHA: falhou.index.get_level_values(0) + DESLOCAMENTO_LINHA_PLANILHA,
            "Coluna": falhou.index.get_level_values(1).astype(str),
            "Valor original": valores.astype(str).to_numpy(),
        }
    )


def _aviso_zeros(df: pd.DataFrame, operacao: Operacao, resumo: ResumoImpacto) -> None:
    """Avisa quando a conversão para número apagaria zeros à esquerda (ex.: códigos)."""
    marcados = pd.concat(
        [df[coluna][marcar_zeros_esquerda(df[coluna])] for coluna in operacao.colunas]
    )
    if marcados.empty:
        return
    resumo.qtd_zeros_esquerda = len(marcados)
    resumo.exemplos_zeros = [str(valor) for valor in marcados.unique()[:MAX_EXEMPLOS]]
    exemplo = resumo.exemplos_zeros[0]
    resumo.avisos.append(
        f'{len(marcados)} valor(es) começam com zero (ex.: "{exemplo}") e perderiam os zeros '
        "ao virar número. Se for código, CEP ou matrícula, mantenha a coluna como texto."
    )


def _resumir(antes: pd.DataFrame, depois: pd.DataFrame, operacao: Operacao) -> ResumoImpacto:
    if operacao.tipo in OPERACOES_DE_LINHA:
        return ResumoImpacto(linhas_removidas=len(antes) - len(depois))
    colunas = operacao.colunas
    resumo = ResumoImpacto(
        celulas_alteradas=int(_celulas_mudadas(antes[colunas], depois[colunas]).sum().sum()),
    )
    if operacao.tipo in OPERACOES_DE_CONVERSAO:
        resumo.falhas_conversao = _tabela_falhas(antes[colunas], depois[colunas])
    else:
        viraram_vazias = antes[colunas].notna() & depois[colunas].isna()
        resumo.celulas_viram_vazias = int(viraram_vazias.sum().sum())
    if operacao.tipo == OP_CONVERTER_NUMERO:
        _aviso_zeros(antes, operacao, resumo)
    return resumo


def simular(df: pd.DataFrame, operacao: Operacao) -> ResumoImpacto:
    """Calcula o impacto da operação sem alterar a planilha."""
    return _resumir(df, _executar(df, operacao), operacao)


def comparar_antes_depois(df: pd.DataFrame, operacao: Operacao) -> pd.DataFrame:
    """Mostra as linhas que a operação mudaria: removidas, ou com antes e depois lado a lado."""
    depois = _executar(df, operacao)
    if operacao.tipo in OPERACOES_DE_LINHA:
        tabela = df.loc[df.index.difference(depois.index, sort=False)].copy()
    else:
        mudou = _celulas_mudadas(df[operacao.colunas], depois[operacao.colunas]).any(axis=1)
        partes = {}
        for coluna in operacao.colunas:
            partes[f"{coluna} (antes)"] = df.loc[mudou, coluna].astype(object)
            partes[f"{coluna} (depois)"] = depois.loc[mudou, coluna].astype(object)
        tabela = pd.DataFrame(partes, index=df.index[mudou])
    tabela.insert(0, COLUNA_LINHA_PLANILHA, tabela.index + DESLOCAMENTO_LINHA_PLANILHA)
    return tabela.reset_index(drop=True)


def aplicar(df: pd.DataFrame, operacoes: list[Operacao]) -> tuple[pd.DataFrame, list[dict]]:
    """Aplica as operações em ordem numa cópia e devolve o resultado e o log.

    O índice original é mantido, para a "Linha na planilha" continuar valendo.
    """
    atual = df.copy()
    log = []
    for operacao in operacoes:
        novo = _executar(atual, operacao)
        resumo = _resumir(atual, novo, operacao)
        log.append(
            {
                "tipo": operacao.tipo,
                "colunas": list(operacao.colunas),
                "parametros": dict(operacao.parametros),
                "descricao": operacao.descricao,
                "data_hora": operacao.data_hora,
                "linhas_removidas": resumo.linhas_removidas,
                "celulas_alteradas": resumo.celulas_alteradas,
                "celulas_viram_vazias": resumo.celulas_viram_vazias,
                "falhas_conversao": len(resumo.falhas_conversao),
            }
        )
        atual = novo
    return atual, log


def desfazer_ultima(
    df_original: pd.DataFrame, operacoes: list[Operacao]
) -> tuple[pd.DataFrame, list[Operacao], list[dict]]:
    """Tira a última operação e recalcula tudo a partir do original."""
    restantes = list(operacoes[:-1])
    df, log = aplicar(df_original, restantes)
    return df, restantes, log
