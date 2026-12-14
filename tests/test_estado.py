"""Testes de utils/estado.py ligados ao histórico (rodam um app mínimo com AppTest)."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from config import STATUS_EXPORTADO, STATUS_IMPORTADO, STATUS_TRATADO
from database.conexao import listar_processamentos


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
