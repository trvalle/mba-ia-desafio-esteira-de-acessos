"""Clientes HTTP com reconciliação antes de cada tentativa de escrita.

Uma única execução por pessoa é pressuposto do contrato. Não há timeout de
leitura: uma escrita lenta deve terminar antes de consultar e repetir.
"""

import asyncio
import hashlib
from collections.abc import Awaitable, Callable
from urllib.parse import quote

import httpx

from esteira.politica import recursos_desligamento

Auditar = Callable[[str, dict], Awaitable[None]]


class ClienteSistemas:
    def __init__(
        self,
        base_url: str,
        auditar: Auditar,
        pedido_id: str,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.auditar = auditar
        self.pedido_id = pedido_id
        self.transport = transport

    def _cliente(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url, transport=self.transport, timeout=httpx.Timeout(10, read=None)
        )

    async def _chamar(self, cliente, metodo, caminho, **kwargs):
        request = cliente.build_request(metodo, caminho, **kwargs)
        detalhe = {"metodo": metodo, "url": str(request.url), "corpo": kwargs.get("json")}
        try:
            response = await cliente.send(request)
        except httpx.TransportError as exc:
            await self.auditar(
                "sistema_http",
                {**detalhe, "status": None, "resultado": {"erro": type(exc).__name__}},
            )
            return None
        try:
            resultado = response.json() if response.content else None
        except ValueError:
            resultado = {"texto": response.text[:2000]}
        await self.auditar(
            "sistema_http", {**detalhe, "status": response.status_code, "resultado": resultado}
        )
        if response.status_code in {408, 425, 429} or response.status_code >= 500:
            return None
        if metodo == "DELETE" and response.status_code == 404:
            return response
        if metodo == "POST" and caminho == "/email/contas" and response.status_code == 409:
            return response
        response.raise_for_status()
        return response

    @staticmethod
    async def _esperar(tentativa):
        await asyncio.sleep(min(0.2 * 2 ** min(tentativa, 5), 5.0))

    async def _ler(self, cliente, caminho, **kwargs):
        tentativa = 0
        while True:
            resposta = await self._chamar(cliente, "GET", caminho, **kwargs)
            if resposta is not None:
                return resposta.json()
            await self._esperar(tentativa)
            tentativa += 1

    async def _presentes(self, cliente, sistema, email, recurso):
        if sistema == "email":
            return email in (await self._ler(cliente, "/email/contas"))["contas"]
        if sistema == "github":
            caminho = f"/github/times/{quote(recurso, safe='')}/membros"
            return email in (await self._ler(cliente, caminho))["membros"]
        if sistema == "chat":
            caminho = f"/chat/canais/{quote(recurso, safe='')}/membros"
            return any(
                r["email"] == email for r in (await self._ler(cliente, caminho))["registros"]
            )
        atribuicoes = await self._atribuicoes(cliente, email)
        return any(r["papel"] == recurso for r in atribuicoes)

    async def _atribuicoes(self, cliente, email):
        return (await self._ler(cliente, "/nuvem/papeis", params={"email": email}))["atribuicoes"]

    async def provisionar(self, sistema: str, email: str, acessos: list[dict]) -> list[str]:
        self._validar(sistema)
        concluidos = []
        async with self._cliente() as cliente:
            for recurso in sorted({a["recurso"] for a in acessos if a["sistema"] == sistema}):
                tentativa = 0
                while not await self._presentes(cliente, sistema, email, recurso):
                    args = {}
                    if sistema == "email":
                        metodo, caminho = "POST", "/email/contas"
                        args["json"] = {"email": email}
                    elif sistema == "github":
                        metodo = "PUT"
                        caminho = f"/github/times/{quote(recurso, safe='')}/membros/{quote(email, safe='')}"
                    elif sistema == "chat":
                        metodo, caminho = "POST", f"/chat/canais/{quote(recurso, safe='')}/membros"
                        args["json"] = {"email": email}
                        chave = hashlib.sha256(
                            f"{self.pedido_id}:{email}:{recurso}".encode()
                        ).hexdigest()
                        args["headers"] = {"Idempotency-Key": chave}
                    else:
                        metodo, caminho = "POST", "/nuvem/papeis"
                        args["json"] = {"email": email, "papel": recurso}
                    resposta = await self._chamar(cliente, metodo, caminho, **args)
                    if resposta is not None:
                        break
                    await self._esperar(tentativa)
                    tentativa += 1
                concluidos.append(f"{sistema}:{recurso}")
        return concluidos

    @staticmethod
    def _validar(sistema):
        if sistema not in {"email", "github", "chat", "nuvem"}:
            raise ValueError(f"Sistema inválido: {sistema}")

    async def revogar(self, sistema: str, email: str) -> list[str]:
        self._validar(sistema)
        revogados = set()
        async with self._cliente() as cliente:
            if sistema == "nuvem":
                tentativa = 0
                while atribuicoes := await self._atribuicoes(cliente, email):
                    # Uma nova leitura após cada exclusão, inclusive após erro,
                    # impede repetir DELETE que gravou e respondeu 504.
                    atribuicao = atribuicoes[0]
                    caminho = f"/nuvem/papeis/{quote(atribuicao['id'], safe='')}"
                    resposta = await self._chamar(cliente, "DELETE", caminho)
                    revogados.add(f"nuvem:{atribuicao['papel']}")
                    if resposta is None:
                        await self._esperar(tentativa)
                        tentativa += 1
                    else:
                        tentativa = 0
            else:
                recursos = ["conta"] if sistema == "email" else recursos_desligamento()[sistema]
                for recurso in recursos:
                    tentativa = 0
                    while await self._presentes(cliente, sistema, email, recurso):
                        if sistema == "email":
                            caminho = f"/email/contas/{quote(email, safe='')}"
                        else:
                            grupo = "times" if sistema == "github" else "canais"
                            caminho = f"/{sistema}/{grupo}/{quote(recurso, safe='')}/membros/{quote(email, safe='')}"
                        resposta = await self._chamar(cliente, "DELETE", caminho)
                        revogados.add(f"{sistema}:{recurso}")
                        if resposta is not None:
                            break
                        await self._esperar(tentativa)
                        tentativa += 1
        return sorted(revogados)
