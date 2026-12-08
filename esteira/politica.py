"""A política, nunca o modelo, determina recursos e aprovações."""

import json
from pathlib import Path

ARQUIVO_POLITICA = Path(__file__).resolve().parents[1] / "dados" / "politica.json"
CAMPOS = {"times_github": "github", "canais": "chat", "papeis_nuvem": "nuvem"}


def _ler() -> dict:
    return json.loads(ARQUIVO_POLITICA.read_text(encoding="utf-8"))


def calcular(time: str, nivel: str) -> list[dict]:
    politica = _ler()
    if time not in politica["por_time"] or nivel not in politica["por_nivel"]:
        raise ValueError("Time ou nível não previsto na política")
    blocos = [politica["todos"], politica["por_time"][time], politica["por_nivel"][nivel]]
    recursos = set()
    for bloco in blocos:
        if bloco.get("email"):
            recursos.add(("email", "conta", False))
        for campo, sistema in CAMPOS.items():
            sensiveis = politica.get("sensiveis", {}).get(campo, [])
            recursos.update(
                (sistema, recurso, recurso in sensiveis) for recurso in bloco.get(campo, [])
            )
    return [
        {"sistema": sistema, "recurso": recurso, "sensivel": sensivel}
        for sistema, recurso, sensivel in sorted(recursos)
    ]


def recursos_desligamento() -> dict[str, list[str]]:
    politica = _ler()
    blocos = [
        politica["todos"],
        *politica["por_time"].values(),
        *politica["por_nivel"].values(),
        politica.get("sensiveis", {}),
    ]
    return {
        sistema: sorted({recurso for bloco in blocos for recurso in bloco.get(campo, [])})
        for campo, sistema in CAMPOS.items()
        if sistema in {"github", "chat"}
    }
