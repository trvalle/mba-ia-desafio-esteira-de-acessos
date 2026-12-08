# Auditoria 02 — correções e revisita da política e dos clientes

Data: 7 de dezembro de 2026. Documento complementar; preserva o retrato registrado em `auditoria-01.md`.

## Correções conferidas por leitura

- `scripts/validar_fluxo.py` agora usa `sys.executable -m nimbus.verificar`, evitando depender de o módulo `uv` existir dentro do ambiente virtual. É a execução CLI do verificador externo, não importação de `nimbus` pela aplicação.
- O passo de paralelismo agora exige que os sistemas participantes dos pares sobrepostos sejam exatamente e-mail, GitHub, chat e nuvem. A lacuna P2 da primeira auditoria foi corrigida.
- `pyproject.toml` agora inclui `testes` e `tests` no `testpaths`. A lacuna de descoberta automática foi corrigida.
- A dependência declarada passou a `google-adk==2.16.0`, que satisfaz a regra do enunciado: série 2, versão exata igual ou posterior a 2.2.0. Esta leitura não substitui o teste de compatibilidade do workflow após sincronizar o ambiente. Os testes desta revisita não importam o ADK e, portanto, não aprovam a migração.

A atualização de dependências após alerta de segurança foi informada pelo responsável principal. Esta revisita não executou o auditor de vulnerabilidades e não declara ausência de vulnerabilidades com base apenas na alteração de versões.

## Escopo e independência

Foram revistos `politica.py` e `sistemas.py` contra os contratos e regras do enunciado original, incluindo o tratamento de falhas que aplicam efeito antes de responder erro. Esses módulos foram escritos anteriormente por este auditor; esta parte é uma autorrevisão aprofundada, não uma segunda implementação independente. As expectativas de política dos novos testes foram transcritas da política original, sem usar funções da produção para calcular o resultado esperado.

Não houve alteração de produção nem execução de endpoints administrativos nesta revisita. Foram acrescentados somente testes e este relatório. O teste real é explicitamente opt-in e exige exclusividade de uso dos simuladores.

## Nova cobertura

O arquivo `tests/test_falhas_revisita.py` contém:

1. **12 casos de política:** quatro times × três níveis; compara conjuntos exatos de sistema, recurso e sensibilidade; verifica a ausência de itens repetidos. As expectativas são tabelas explícitas independentes de `calcular`.
2. **12 casos HTTP offline:** quatro sistemas × três modos (`grava_e_falha`, `lento`, `indisponivel`). Cada caso provisiona, repete o provisionamento, revoga e repete a revogação. O double registra os efeitos, rejeita uma segunda escrita sobre o mesmo efeito, preserva um terceiro usuário e confere a auditoria. A entrada também contém um recurso repetido. O modo indisponível falha duas vezes antes de aplicar; grava-e-falha retorna 504 após criação e após remoção.
3. **8 casos reais opt-in:** quatro sistemas × dois modos (`grava_e_falha`, `lento`), cobrindo criação, repetição, remoção e repetição contra Nimbus. Inspecionam efeitos reais no registro e preservação de Priscila. Cada caso gera `docs/evidencias/revisita-<sistema>-<modo>.json`, com horários, estado, trilha e registro.

O modo lento offline verifica explicitamente que o timeout de leitura enviado pelo httpx é `None`, além de aguardar resposta atrasada. O caso real usa atraso adicional de 100 ms para manter a matriz curta. Isso prova comportamento configurado e fumaça do modo lento; não representa um teste de espera de vários minutos.

## Resultado executado

Comando: `.venv/Scripts/python.exe -m pytest tests/test_falhas_revisita.py -k 'not reais' -q`.

**24 aprovados, 8 deselecionados, em 0,36 segundo.** Ruff no novo arquivo: **sem achados**. Nenhuma chamada ao Gemini, Nimbus ou MCP foi feita por esses testes offline. Não foi encontrado defeito de produção reproduzível nesta matriz dentro do escopo de um pedido por vez e das falhas descritas.

## Integração real ainda pendente nesta autoria

O responsável pela execução conjunta pode rodar, sem outra suíte usando os simuladores:

```powershell
$env:NIMBUS_INTEGRACAO='1'
python -m uv run --no-sync pytest tests/test_falhas_revisita.py -k reais -q
```

Os casos restauram o estado de Nimbus antes de cada cenário. Não devem rodar em paralelo com `tests/test_integracao.py`, `scripts/validar_fluxo.py` ou outra validação administrativa. Não foram executados por este auditor; seus arquivos de evidência só devem ser apresentados como aprovados após a execução efetiva.

Continuam distintos: passar clientes/política, passar ADK/MCP/Nimbus com modelo controlado e passar o fluxo completo com Gemini. Esta revisita comprova apenas o primeiro grupo por execução própria. Publicação, execução Gemini e compatibilidade após atualização do ADK devem ser documentadas por evidências correspondentes.
