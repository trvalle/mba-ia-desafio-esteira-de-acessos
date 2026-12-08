"""O relatório não pode dar aprovação oficial a configuração alternativa."""

from types import SimpleNamespace

import pytest

from scripts.validar_fluxo import Avaliacao, Bloqueio


@pytest.mark.parametrize(
    "porta,externa,esperado,codigo",
    [(8000, False, "aprovado", 0), (8088, False, "parcial", 3), (8000, True, "parcial", 3)],
)
def test_resultado_distingue_configuracao_oficial(
    tmp_path, monkeypatch, porta, externa, esperado, codigo
):
    avaliacao = Avaliacao(
        SimpleNamespace(porta=porta, api_externa=externa, saida=tmp_path / "resultado.json")
    )
    monkeypatch.setattr(
        avaliacao, "comando", lambda *a, **k: SimpleNamespace(stdout="commit-teste")
    )
    for numero in range(1, 13):
        monkeypatch.setattr(avaliacao, f"passo{numero}", lambda: None)
    assert avaliacao.executar() == codigo
    assert avaliacao.evidencia["resultado"] == esperado


def test_reinicio_aguarda_liberacao_listener(tmp_path, monkeypatch):
    avaliacao = Avaliacao(SimpleNamespace(porta=8088, api_externa=False))
    estados = iter([True, True, False])
    pausas = []
    monkeypatch.setattr(avaliacao, "porta_aberta", lambda porta: next(estados))
    monkeypatch.setattr("scripts.validar_fluxo.time.sleep", pausas.append)
    avaliacao.aguardar_porta_livre(8088)
    assert pausas == [0.1, 0.1]


def test_reinicio_aborta_quando_listener_nao_libera(monkeypatch):
    avaliacao = Avaliacao(SimpleNamespace(porta=8088, api_externa=False))
    tempos = iter([0, 11])
    monkeypatch.setattr(avaliacao, "porta_aberta", lambda porta: True)
    monkeypatch.setattr("scripts.validar_fluxo.time.monotonic", lambda: next(tempos))
    with pytest.raises(Bloqueio, match="nenhum processo externo foi interrompido"):
        avaliacao.aguardar_porta_livre(8088)


def test_estrutura_rejeita_cargo_errado_mesmo_com_acessos_corretos():
    pedido = {
        "pedido": {
            "tipo": "admissao",
            "pessoa": "Carla Mendes",
            "time": "risco",
            "cargo": "analista-de-produto",
            "nivel": "pleno",
        }
    }
    with pytest.raises(AssertionError, match="estruturado divergente"):
        Avaliacao.estruturado(pedido, "Carla Mendes", "risco", "engenheiro-de-software", "pleno")
    pedido["pedido"]["cargo"] = "engenheiro-de-software"
    Avaliacao.estruturado(pedido, "Carla Mendes", "risco", "engenheiro-de-software", "pleno")


@pytest.mark.parametrize("campo", ["id", "mensagem", "gestor", "acessos"])
def test_pendencia_incompleta_nao_passa(campo):
    pendencia = {
        "id": "p",
        "mensagem": "Aprovar?",
        "tipo": "aprovacao",
        "gestor": {"nome": "Sofia Arantes"},
        "acessos": [
            {"sistema": "github", "recurso": "infraestrutura"},
            {"sistema": "nuvem", "recurso": "deploy-producao"},
        ],
    }
    pedido = {"situacao": "aguardando_resposta", "pendencia": pendencia}
    Avaliacao.pendente(pedido, "aprovacao")
    del pendencia[campo]
    with pytest.raises(AssertionError):
        Avaliacao.pendente(pedido, "aprovacao")


def test_trilha_nao_pode_perder_evento_no_reinicio():
    antes = [{"etapa": "pedido_estruturado"}, {"etapa": "solicitacao_aprovacao"}]
    Avaliacao.trilha_preservada(antes, antes.copy())
    with pytest.raises(AssertionError, match="perdeu registros"):
        Avaliacao.trilha_preservada(antes, antes[1:])


def test_trilha_deve_conter_decisao_verdadeira_da_pendencia(monkeypatch):
    avaliacao = Avaliacao(SimpleNamespace(porta=8088, api_externa=False))
    avaliacao.tiago = {"pedido_id": "tiago", "pendencia": {"id": "correta"}}
    trilha = [
        {"horario": "agora", "etapa": etapa, "detalhe": detalhe}
        for etapa, detalhe in [
            ("pedido_estruturado", {}),
            ("sistema_http", {}),
            ("decisao_gestor", {"pendencia_id": "correta", "resposta": {"aprovado": False}}),
        ]
    ]
    monkeypatch.setattr(avaliacao, "requisicao", lambda *a, **k: trilha)
    try:
        with pytest.raises(AssertionError, match="aprovação verdadeira"):
            avaliacao.passo11()
        trilha[-1]["detalhe"] = {"pendencia_id": "outra", "resposta": {"aprovado": True}}
        with pytest.raises(AssertionError, match="aprovação verdadeira"):
            avaliacao.passo11()
    finally:
        avaliacao.http.close()
