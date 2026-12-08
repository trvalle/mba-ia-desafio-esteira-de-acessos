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
