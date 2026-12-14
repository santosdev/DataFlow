"""Testes de utils/estado.py (rodam um app mínimo com AppTest)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from config import OP_APARAR_ESPACOS, STATUS_EXPORTADO, STATUS_IMPORTADO, STATUS_TRATADO
from database.conexao import listar_processamentos
from services.analise import mapeamento_vazio


def _app_registrar(caminho_banco: str) -> None:
    """Script do AppTest: importa, registra, trata, registra e exporta."""
    from pathlib import Path

    import pandas as pd
    import streamlit as st

    from config import OP_REMOVER_DUPLICATAS
    from services.limpeza import aplicar, confirmar_operacao, criar_operacao
    from utils.estado import (
        obter_aviso_banco,
        obter_df_original,
        registrar_processamento,
        salvar_importacao,
        salvar_tratamento,
        voltar_ao_original,
    )

    caminho = Path(caminho_banco)
    etapa = st.session_state.get("etapa", 0)
    if etapa == 0:
        df = pd.DataFrame({"Cliente": ["Ana", "Ana", "Bruno"], "Valor": [1.0, 1.0, 2.0]})
        salvar_importacao(df, "clientes.csv")
        registrar_processamento(caminho=caminho)
    elif etapa == 1:
        operacoes = [confirmar_operacao(criar_operacao(OP_REMOVER_DUPLICATAS, []))]
        df, log = aplicar(obter_df_original(), operacoes)
        salvar_tratamento(df, operacoes, log)
        registrar_processamento(caminho=caminho)
    elif etapa == 2:
        registrar_processamento(exportou=True, caminho=caminho)
    elif etapa == 3:
        voltar_ao_original()
        registrar_processamento(caminho=caminho)
    st.session_state["aviso"] = obter_aviso_banco()


def _rodar(app: AppTest, etapa: int) -> None:
    app.session_state["etapa"] = etapa
    app.run()
    assert not app.exception


def test_registrar_com_caminho_invalido_nao_lanca_e_guarda_aviso(tmp_path: Path) -> None:
    arquivo = tmp_path / "sou_um_arquivo.txt"
    arquivo.write_text("x", encoding="utf-8")
    app = AppTest.from_function(_app_registrar, args=(str(arquivo / "dataflow.db"),))
    _rodar(app, 0)
    assert "histórico" in app.session_state["aviso"]
    # O fluxo segue: tratar com o banco quebrado também não derruba nada.
    _rodar(app, 1)
    assert app.session_state["aviso"]


def test_ciclo_de_um_processamento_usa_um_registro_so(tmp_path: Path) -> None:
    caminho = tmp_path / "dataflow.db"
    app = AppTest.from_function(_app_registrar, args=(str(caminho),))

    _rodar(app, 0)
    assert app.session_state["aviso"] is None
    assert listar_processamentos(caminho)["status"].tolist() == [STATUS_IMPORTADO]

    _rodar(app, 1)
    tabela = listar_processamentos(caminho)
    assert tabela["status"].tolist() == [STATUS_TRATADO]
    assert tabela["qtd_registros"].tolist() == [2]
    assert tabela["qtd_corrigidos"].tolist() == [1]

    _rodar(app, 2)
    assert listar_processamentos(caminho)["status"].tolist() == [STATUS_EXPORTADO]

    # Exportado não volta atrás, mas as contagens acompanham o desfazer.
    _rodar(app, 3)
    tabela = listar_processamentos(caminho)
    assert tabela["status"].tolist() == [STATUS_EXPORTADO]
    assert tabela["qtd_registros"].tolist() == [3]
    assert tabela["qtd_corrigidos"].tolist() == [0]


def test_nova_importacao_cria_outro_registro(tmp_path: Path) -> None:
    caminho = tmp_path / "dataflow.db"
    app = AppTest.from_function(_app_registrar, args=(str(caminho),))
    _rodar(app, 0)
    _rodar(app, 0)
    assert len(listar_processamentos(caminho)) == 2


def _app_diagnostico() -> None:
    """Script do AppTest: lê o diagnóstico antes e depois de importar."""
    import pandas as pd
    import streamlit as st

    from utils.estado import obter_diagnostico, salvar_importacao

    st.session_state["antes"] = obter_diagnostico()
    df = pd.DataFrame({"Cliente": ["Ana", "Ana", None]})
    salvar_importacao(df, "clientes.csv")
    primeiro = obter_diagnostico()
    st.session_state["duplicatas"] = primeiro.qtd_duplicatas
    st.session_state["vazias"] = primeiro.qtd_celulas_vazias
    st.session_state["mesmo_objeto"] = obter_diagnostico() is primeiro


def test_obter_diagnostico_da_original_calculado_uma_vez() -> None:
    app = AppTest.from_function(_app_diagnostico)
    app.run()
    assert not app.exception
    assert app.session_state["antes"] is None
    assert app.session_state["duplicatas"] == 1
    assert app.session_state["vazias"] == 1
    assert app.session_state["mesmo_objeto"]


def _app_ciclo_sessao() -> None:
    """Script do AppTest: importa, trata duas vezes, desfaz, mapeia e reimporta."""
    import pandas as pd
    import streamlit as st

    from config import MAP_VALOR, OP_APARAR_ESPACOS, OP_REMOVER_DUPLICATAS
    from services.limpeza import aplicar, confirmar_operacao, criar_operacao
    from utils import estado

    r = {"tem_dados_antes": estado.tem_dados(), "mapa_inicial": estado.obter_mapeamento()}
    original = pd.DataFrame({"Nome": [" Ana", " Ana", "Bia"]})
    estado.salvar_importacao(original, "nomes.csv")
    r["nome"] = estado.obter_nome_arquivo()
    r["tem_dados"] = estado.tem_dados()
    r["atual_eh_original"] = estado.obter_df_atual() is original
    r["tratado_inicial"] = estado.obter_df_tratado()

    operacoes = [
        confirmar_operacao(criar_operacao(OP_APARAR_ESPACOS, ["Nome"])),
        confirmar_operacao(criar_operacao(OP_REMOVER_DUPLICATAS, [])),
    ]
    df, log = aplicar(original, operacoes)
    estado.salvar_tratamento(df, operacoes, log)
    r["linhas_tratado"] = len(estado.obter_df_atual())
    r["qtd_operacoes"] = len(estado.obter_operacoes())
    r["qtd_log"] = len(estado.obter_log())

    estado.desfazer_ultima_operacao()
    r["linhas_apos_desfazer"] = len(estado.obter_df_atual())
    r["tipos_apos_desfazer"] = [op.tipo for op in estado.obter_operacoes()]
    estado.desfazer_ultima_operacao()
    r["tratado_apos_desfazer_tudo"] = estado.obter_df_tratado()
    r["log_apos_desfazer_tudo"] = estado.obter_log()

    mapa = {**estado.obter_mapeamento(), MAP_VALOR: "Nome"}
    estado.salvar_mapeamento(mapa)
    mapa[MAP_VALOR] = "alterado fora"
    r["mapa_salvo"] = estado.obter_mapeamento()[MAP_VALOR]

    estado.salvar_importacao(pd.DataFrame({"X": [1]}), "outra.csv")
    r["mapa_apos_reimportar"] = estado.obter_mapeamento()[MAP_VALOR]
    r["operacoes_apos_reimportar"] = estado.obter_operacoes()
    st.session_state["r"] = r


def test_ciclo_de_sessao_importar_tratar_desfazer_e_mapear() -> None:
    app = AppTest.from_function(_app_ciclo_sessao)
    app.run()
    assert not app.exception
    r = app.session_state["r"]
    assert r["tem_dados_antes"] is False
    assert r["mapa_inicial"] == mapeamento_vazio()
    assert r["nome"] == "nomes.csv"
    assert r["tem_dados"] is True
    assert r["atual_eh_original"] is True
    assert r["tratado_inicial"] is None
    assert (r["linhas_tratado"], r["qtd_operacoes"], r["qtd_log"]) == (2, 2, 2)
    # Desfazer recalcula a partir da original: sem a remoção de duplicatas, volta a 3 linhas.
    assert r["linhas_apos_desfazer"] == 3
    assert r["tipos_apos_desfazer"] == [OP_APARAR_ESPACOS]
    assert r["tratado_apos_desfazer_tudo"] is None
    assert r["log_apos_desfazer_tudo"] == []
    assert r["mapa_salvo"] == "Nome"
    assert r["mapa_apos_reimportar"] is None
    assert r["operacoes_apos_reimportar"] == []
