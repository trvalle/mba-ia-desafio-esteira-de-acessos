import pytest

from esteira.politica import calcular, recursos_desligamento


def test_soma_politica_e_marca_sensiveis():
    acessos = calcular("plataforma", "senior")
    assert {(a["sistema"], a["recurso"]) for a in acessos if a["sensivel"]} == {
        ("github", "infraestrutura"),
        ("nuvem", "deploy-producao"),
    }
    assert {a["recurso"] for a in acessos if a["sistema"] == "nuvem"} == {
        "leitura-basica",
        "infra-leitura",
        "deploy-homolog",
        "deploy-producao",
    }
    assert len(acessos) == len({(a["sistema"], a["recurso"]) for a in acessos})
    assert {"sistema": "email", "recurso": "conta", "sensivel": False} in acessos


def test_perfil_sem_sensiveis_e_rejeicao_de_perfil_invalido():
    assert not any(a["sensivel"] for a in calcular("risco", "pleno"))
    with pytest.raises(ValueError):
        calcular("juridico", "pleno")
    with pytest.raises(ValueError):
        calcular("dados", "diretor")


def test_desligamento_varre_todos_times_e_canais():
    recursos = recursos_desligamento()
    assert set(recursos["github"]) == {
        "pagamentos",
        "risco",
        "plataforma",
        "infraestrutura",
        "dados",
    }
    assert set(recursos["chat"]) == {
        "geral",
        "avisos",
        "pagamentos",
        "risco",
        "plataforma",
        "dados",
    }
