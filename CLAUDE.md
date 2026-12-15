# CLAUDE.md

Orientações para o Claude Code neste repositório.

## Projeto

`agent-website` — landing page pública da Lab019 (lab019.ai), voltada ao
pequeno empreendedor (linguagem de negócio, pt-BR). Site estático — HTML +
CSS + um pouco de JS em `site/` — publicado no GitHub Pages via GitHub
Actions a cada push na `main` (sem build, sem framework).

Nota: não confundir com o `lab019-website` (site institucional Hugo +
Tailwind) — são repos e deploys distintos.

## Comandos

Não há build nem suíte de testes — o GitHub Pages publica o diretório `site/`
como está:

- Preview local: `python3 -m http.server -d site 8000`
- Testes: `python3 -m unittest discover -s tests`. O preço vem de tokens `{{plan_price|…}}` (e `{{plan_price_number|…}}`, o mesmo valor em decimal com ponto, usado no JSON-LD de `/preco/`) renderizados por `scripts/render_pricing.py` no `deploy.yml`, que lê `GET <PUBLIC_API_BASE>/billing/v1/public/plan` (padrão `https://api.lab019.ai`) a cada build; nenhum valor fica no repo nem em Variable, e billing fora do ar falha o build com mensagem "billing …". O preview local mostra só os fallbacks (rode o script numa cópia de `site/` para ver os valores).
- SDK JS v1 (`site/sdk/v1/lab019.js`, módulo ES sem dependência, servido em `/sdk/v1/lab019.js`): testes com `node --test tests/sdk/*.test.mjs` (gateway simulado em `tests/sdk/mock_gateway.mjs`); contrato em https://docs.lab019.ai/guias/sdk-chat-no-site. A conversa da home é o widget embutido da plataforma (`https://app.lab019.ai/widget/v1/embed.js`, formato inline na área `#conversa-lab019`, chave do site da org 20036512 no `<meta name="lab019-widget-key">`); `assets/home.js` só carrega o widget e liga os botões `data-ask` a `Lab019Widget.send`. A aparência (incluindo visual do campo, frases e ritmo, linha de status, altura e alinhamento, desde a LIC-4062: o loader é o snippet mínimo, sem `data-composer-*`), as sugestões e o link "Testar grátis" ficam na configuração da chave (painel); os botões de contato do widget ficam desligados e a faixa de WhatsApp/telefone usa os números fixos do site (`site-lines.js`, decisão 433). O SDK segue publicado para os clientes, mas a home não o usa mais (o `chat.js` saiu na LIC-3778; o chat próprio da home, na LIC-3899).
- Deploy: automático no push para `main` (`.github/workflows/deploy.yml`);
  também acionável via workflow_dispatch. O mesmo deploy preenche o `<lastmod>`
  de cada rota do `site/sitemap.xml` com a data do último commit da página
  (`scripts/render_sitemap.py site`, exige o checkout completo, `fetch-depth: 0`);
  o `sitemap.xml` do repo fica sem `lastmod`.

Como não há lint nem suíte de testes, o equivalente aqui ao "lint e testes
verdes" e ao "toda mudança vem com teste" dos padrões da plataforma é:
HTML/CSS válidos, links e assets funcionando no preview local e o deploy do
Pages verde — mudanças se provam no preview, sem inventar harness de teste
para o site estático.

## Padrões da plataforma Lab019

Este repositório faz parte da plataforma de agentes da Lab019:

- `agent-runtime` — motor do agente (FastAPI SSE + LangGraph + MCP)
- `agent-gateway` — camada de canais (voz/LiveKit, Telegram, WhatsApp, widget)
- `agent-web` — front-end web (React + TypeScript)
- `agent-handoff` — vertical de atendimento humano
- `agent-base-tools` — MCP server de tools first-party (scheduler etc.)
- `agent-billing` — metering + wallet/billing por tenant
- `agent-secrets` — broker de segredos (BYOK)
- `agent-observability` — stack Prometheus + Grafana
- `agent-operation` — stack local unificada (docker compose) + IaC/deploy
- `lab019-website` — site institucional (Hugo + Tailwind)
- `agent-website` — landing page pública (site estático + GitHub Pages)

Todos os repos seguem os mesmos padrões abaixo.

### Qualidade de código

- **Lint e testes verdes antes de qualquer commit/push.** Use os comandos da
  seção "Comandos" deste repo. O CI é estrito: nada de `|| true`, checks
  pulados ou testes desabilitados para "resolver depois".
- **Conventional Commits** (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`,
  `ci:`, `chore:`), com escopo quando ajudar (ex.: `fix(widget): ...`). A
  mensagem explica o porquê, não só o quê.
- **SEMVER automatizado**: a cada push na `main`, o workflow `release` calcula
  a próxima versão a partir dos Conventional Commits (`fix:` → patch, `feat:`
  → minor, `BREAKING CHANGE`/`!` → major), cria a tag `vX.Y.Z` e publica um
  GitHub Release. Nos serviços com imagem Docker, a imagem no GHCR também
  recebe a tag da versão. O tipo do commit define a versão — escolha com
  cuidado.
- **Toda mudança de comportamento vem com teste.** Bug fix inclui teste de
  regressão que falharia sem o fix; feature nova cobre casos de borda, não só
  o happy path. O teste deve provar o que o nome/docstring afirma.
- **Siga o idioma do código existente** — nomes, estrutura, densidade de
  comentários. Não introduza dependência nova sem necessidade clara.
- **PRs pequenos e focados**, com descrição que explica o porquê.
- **Nunca commitar segredos** (`.env`, tokens, chaves, `secrets.json`) — use
  os arquivos `.example` correspondentes.

### Adversarial review quando o PR fica "ready for review"

Sempre que um PR acompanhado deste repositório fica **ready for review** — um
evento `<github-webhook-activity>` reporta que o PR saiu de draft (ou ele já
nasce non-draft) — dispare automaticamente:

1. **Subagent read-only** (sem Edit/Write/commit/push) faz um review
   **adversarial** do diff do PR contra a base: tenta **refutar** a correção
   do código, caçando defeitos reais introduzidos — lógica/correção, race
   conditions, lifecycle e vazamento de recursos, contratos quebrados entre
   serviços, buracos de tipo, casos de borda e testes que não provam o que
   afirmam. Retorna uma lista ranqueada e concreta com `arquivo:linha` e um
   cenário de falha por finding, separando **CONFIRMED** de **PLAUSIBLE**.
2. **Triagem no agente principal** — avalie os findings você mesmo; não
   aplique tudo cegamente:
   - Corrija e pushe os claramente reais, pequenos e dentro do escopo.
   - Pergunte ao usuário (AskUserQuestion) sobre os ambíguos ou arquiteturais.
   - Descarte falsos positivos, dizendo brevemente o que descartou e porquê.
3. Reporte um resumo curto do resultado (findings mantidos, corrigidos e
   descartados). Seja frugal em comentários no GitHub.
