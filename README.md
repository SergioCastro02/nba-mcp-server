# NBA MCP Server

> 🇺🇸 [Read in English](README.en.md) · Esta é a versão em português.

[![CI](https://github.com/SergioCastro02/nba-mcp-server/actions/workflows/ci.yml/badge.svg)](https://github.com/SergioCastro02/nba-mcp-server/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

Um servidor [Model Context Protocol](https://modelcontextprotocol.io) (MCP, um
padrão para ligar ferramentas a modelos de linguagem) que dá a qualquer cliente
compatível com MCP (Claude Desktop, Cursor, VS Code, um agente LangGraph próprio)
acesso ao vivo a estatísticas da NBA, classificações, elencos, placares e box scores.

```
"Compare a pontuação de LeBron James e Kevin Durant nos playoffs."
"Quem liderou a liga em assistências em 2023-24?"
"Qual foi o placar final e quem mais pontuou no jogo 0042300405?"
```

O LLM responde a isso chamando ferramentas deste servidor: sem dados fixos no código
e sem raspagem de página dentro do prompt.

---

## Por que este projeto existe

A maioria das demos de "LLM + API" liga uma API a um chatbot com código de cola. O MCP
troca a cola por um protocolo: você escreve o servidor uma vez e todo cliente
compatível pode usá-lo. Este repositório é um exemplo pequeno e com cara de produção
disso: cache, tratamento de erros, separação limpa entre dados e protocolo, testes e
dois transportes (stdio + HTTP).

## Ferramentas

| Ferramenta | O que faz |
|------|--------------|
| `find_player(name)` | Resolve o nome de um jogador → `player_id` |
| `find_team(name)` | Resolve nome, cidade ou sigla de um time → `team_id` |
| `list_teams()` | Os 30 times com seus ids |
| `player_career_stats(player_id)` | Médias da carreira e dos playoffs + temporada a temporada |
| `league_standings(season)` | Classificação por conferência em uma temporada |
| `team_roster(team_id, season)` | Elenco com posição, idade e experiência |
| `stat_leaders(season, stat, limit)` | Líderes por jogo (pontos/rebotes/assistências/…) |
| `scoreboard(game_date)` | Jogos e placares de uma data (padrão: hoje) |
| `game_boxscore(game_id)` | Placar final + 5 maiores pontuadores de cada lado |

Toda ferramenta devolve `{"ok": true, "data": ...}` ou `{"ok": false, "error": "..."}`,
para o modelo poder se corrigir diante de um nome errado em vez de inventar uma resposta.

### Recursos (resources)

| URI | Conteúdo |
|-----|----------|
| `nba://teams` | Os 30 times com ids (JSON) |
| `nba://glossary` | O que cada campo de estatística significa (Markdown) |

### Prompts

| Prompt | Argumentos |
|--------|-----------|
| `scouting_report` | `player_name`, `focus` (overall/offense/defense/playoffs) |
| `compare_players` | `player_a`, `player_b` |

Os dois guiam o modelo a chamar as ferramentas e a apoiar cada afirmação nos números
devolvidos.

## Arquitetura

```mermaid
flowchart TD
    C["cliente MCP<br/>Claude Desktop / Cursor / agente do nba-scout"] -->|"JSON-RPC: stdio ou HTTP em streaming"| S
    S["server.py<br/>esquemas das ferramentas a partir de docstrings e type hints,<br/>envelope {ok, data | error}"] --> N
    N["nba_client.py<br/>normaliza as linhas de 80 colunas do nba_api<br/>em dicionários pequenos, bons para LLM"] --> K
    K["cache.py<br/>cache em disco com TTL: placares 5 min, estatísticas da temporada 6 h, elencos 30 dias"] --> A
    A["nba_api"] --> W[("stats.nba.com")]
```

O `nba_client.py` não depende do MCP de propósito, para a mesma camada de dados poder
ser reaproveitada fora do protocolo.

## Quem usa

O [`nba-scout`](https://github.com/SergioCastro02/nba-scout), um assistente de NBA com
vários agentes (LangGraph + RAG), usa estas ferramentas no seu agente de estatísticas.
Aponte-o para este servidor com `NBA_SCOUT_MCP_SERVER_URL=http://localhost:8000/mcp`.

## Instalação

```bash
git clone https://github.com/SergioCastro02/nba-mcp-server
cd nba-mcp-server
python -m venv .venv && . .venv/Scripts/activate   # ou source .venv/bin/activate
pip install -e ".[dev]"
```

## Como rodar

```bash
nba-mcp-server                          # stdio (para Claude Desktop / Cursor)
nba-mcp-server --http                   # HTTP em streaming, em http://localhost:8000/mcp
nba-mcp-server --http --host 0.0.0.0    # escuta em todas as interfaces (contêineres)
```

`GET /healthz` devolve `{"status": "ok"}` para balanceadores de carga e verificações de
saúde de contêineres.

### Claude Desktop

Adicione ao `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "nba": {
      "command": "nba-mcp-server"
    }
  }
}
```

(Use o caminho absoluto do executável da `.venv` se ele não estiver no seu PATH.)

### MCP Inspector

```bash
npx @modelcontextprotocol/inspector nba-mcp-server
```

### Demo de ponta a ponta

Sobe o servidor como subprocesso e o conduz por stdio, exatamente como um cliente de
verdade: resolve nomes em ids, compara as estatísticas de playoffs de dois jogadores e
busca líderes da temporada e um box score:

```bash
python examples/mcp_client_demo.py
```

## Deploy na AWS

Stack em Terraform para ECS Fargate + ALB + CloudWatch em [`infra/`](infra/README.md).

## Desenvolvimento

```bash
ruff check .
pytest
```

## Roteiro

- [x] `resources` para dados de referência fixos (`nba://teams`, `nba://glossary`)
- [x] `prompts` (`scouting_report`, `compare_players`)
- [x] Infraestrutura como código para publicar o transporte HTTP no AWS ECS Fargate: veja [`infra/`](infra/)
- [x] Workflow de deploy contínuo (GitHub OIDC -> ECR -> ECS, disparo manual): veja [`infra/`](infra/README.md)
- [ ] Subir uma URL de demo pública
- [ ] Publicar no PyPI (empacotamento e workflow de publicação confiável prontos: veja [RELEASING.md](RELEASING.md))

Este servidor é a camada de ferramentas de um projeto maior: uma plataforma de análise
de NBA com vários agentes (orquestração LangGraph + RAG sobre notícias e resumos +
AWS Bedrock).

## Fonte dos dados e limites

Os dados vêm do `stats.nba.com` pelo [`nba_api`](https://github.com/swar/nba_api).
Essa fonte não é oficial e tem limite de requisições; o cache em disco absorve a
maioria das chamadas repetidas. Sem vínculo com a NBA.

## Licença

MIT
