"""Opt-in: reinício de processo HTTP real com BaseLlm controlado, sem Gemini."""

import json
import os
import socket
import subprocess
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import httpx
import pytest

pytestmark = pytest.mark.skipif(
    os.getenv("NIMBUS_INTEGRACAO") != "1", reason="Integração local opt-in com processos próprios"
)
RAIZ = Path(__file__).resolve().parents[1]


def test_reinicio_processo_http(tmp_path):
    evidencia = {
        "inicio": datetime.now(timezone.utc).isoformat(),
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=RAIZ, text=True
        ).strip(),
        "adk": version("google-adk"),
        "porta_api": 8088,
        "limites": "BaseLlm controlado; Gemini NOT RUN; porta alternativa 8088, não oficial 8000",
        "status": "em_execucao",
        "processos": [],
    }
    processos = []
    arquivos = []
    destino = RAIZ / "docs/evidencias/reinicio-http.json"

    def ocupado(porta):
        with socket.socket() as sock:
            return sock.connect_ex(("127.0.0.1", porta)) == 0

    def parar(processo):
        if processo.poll() is None:
            processo.terminate()
            try:
                processo.wait(timeout=10)
            except subprocess.TimeoutExpired:
                processo.kill()
                processo.wait(timeout=10)

    def iniciar(nome, argumentos, porta):
        assert not ocupado(porta), f"Porta {porta} ocupada; nenhum processo externo será encerrado"
        log = (tmp_path / f"{nome}-{len(processos)}.log").open("w", encoding="utf-8")
        arquivos.append(log)
        ambiente = {
            **os.environ,
            "ESTEIRA_DATA_DIR": str(tmp_path / "bancos"),
            "DIRETORIO_URL": "http://127.0.0.1:8765/mcp",
            "SISTEMAS_URL": "http://127.0.0.1:8100",
        }
        processo = subprocess.Popen(
            [sys.executable, *argumentos],
            cwd=RAIZ,
            env=ambiente,
            stdout=log,
            stderr=subprocess.STDOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        processos.append(processo)
        evidencia["processos"].append({"nome": nome, "pid": processo.pid})
        for _ in range(120):
            assert processo.poll() is None, f"Processo {nome} encerrou; veja logs em {tmp_path}"
            if ocupado(porta):
                return processo
            time.sleep(0.25)
        raise AssertionError(f"Processo {nome} não abriu porta")

    try:
        for porta in (8100, 8765, 8088):
            assert not ocupado(porta), (
                f"Porta {porta} ocupada; execução abortada sem alterar serviços externos"
            )
        iniciar("sistemas", ["-m", "nimbus.sistemas"], 8100)
        iniciar("mcp", ["-m", "nimbus.diretorio_mcp"], 8765)
        comando_api = [
            "-m",
            "uvicorn",
            "tests.app_http_controlada:criar_app_controlada",
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            "8088",
        ]
        api1 = iniciar("api1", comando_api, 8088)
        with httpx.Client(base_url="http://127.0.0.1:8088", timeout=120) as cliente:
            estrutura = {
                "tipo": "admissao",
                "pessoa": "Tiago Prado",
                "time": "plataforma",
                "cargo": "engenheiro-de-software",
                "nivel": "senior",
            }
            resposta = cliente.post("/pedidos", json={"texto": json.dumps(estrutura)})
            assert resposta.status_code == 201
            pedido = resposta.json()
            assert pedido["situacao"] == "aguardando_resposta"
            assert pedido["pendencia"]["tipo"] == "aprovacao"
            caminho = f"/pedidos/{pedido['pedido_id']}"
            trilha = cliente.get(caminho + "/trilha").json()
            evidencia["pedido_antes"] = pedido
            evidencia["trilha_antes"] = trilha
            parar(api1)
            assert api1.poll() is not None
            # O Windows pode liberar o listener alguns instantes após wait().
            for _ in range(40):
                if not ocupado(8088):
                    break
                time.sleep(0.1)
            api2 = iniciar("api2", comando_api, 8088)
            assert api2.pid != api1.pid
            assert cliente.get(caminho).json() == pedido
            assert cliente.get(caminho + "/trilha").json() == trilha
            corpo = {"pendencia_id": pedido["pendencia"]["id"], "resposta": {"aprovado": True}}
            resposta = cliente.post(caminho + "/respostas", json=corpo)
            assert resposta.status_code == 200
            assert resposta.json()["situacao"] == "concluido"
            evidencia["pedido_depois"] = resposta.json()
            resultado = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "nimbus.verificar",
                    "--pessoa",
                    "tiago.prado@nimbus.dev",
                    "--time",
                    "plataforma",
                    "--cargo",
                    "engenheiro-de-software",
                    "--nivel",
                    "senior",
                ],
                cwd=RAIZ,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            evidencia["verificador"] = {"codigo": resultado.returncode, "saida": resultado.stdout}
            assert resultado.returncode == 0, resultado.stdout
            registro = httpx.get("http://127.0.0.1:8100/admin/registro").json()
            assert cliente.post(caminho + "/respostas", json=corpo).status_code == 409
            assert httpx.get("http://127.0.0.1:8100/admin/registro").json() == registro
            assert not any(item["efeito"] == "duplicado" for item in registro)
            evidencia["registro"] = registro
            evidencia["trilha_depois"] = cliente.get(caminho + "/trilha").json()
            evidencia["replay_status"] = 409
            evidencia["status"] = "PASS"
    except Exception as erro:
        evidencia["status"] = "FAIL"
        evidencia["erro"] = {"classe": type(erro).__name__, "mensagem": str(erro)}
        raise
    finally:
        for processo in reversed(processos):
            parar(processo)
        for arquivo in arquivos:
            arquivo.close()
        evidencia["processos_proprios_encerrados"] = all(p.poll() is not None for p in processos)
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(json.dumps(evidencia, ensure_ascii=False, indent=2), encoding="utf-8")
