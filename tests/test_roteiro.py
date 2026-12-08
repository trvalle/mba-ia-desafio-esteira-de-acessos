"""O relatório não pode dar aprovação oficial a configuração alternativa."""

from types import SimpleNamespace

import pytest

from scripts.validar_fluxo import Avaliacao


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
