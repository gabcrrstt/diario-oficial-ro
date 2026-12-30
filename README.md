# 📰 Diário Oficial RO

Busca por palavra-chave, filtros e alertas RSS nos diários oficiais municipais de Rondônia, sem servidor.

[![CI](https://github.com/gabcrrstt/diario-oficial-ro/actions/workflows/ci.yml/badge.svg)](https://github.com/gabcrrstt/diario-oficial-ro/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.12-2dd4bf)
![Site](https://img.shields.io/badge/site-HTML%20%2B%20JS%20puro-a78bfa)
![License](https://img.shields.io/badge/license-MIT-f5c069)

**Demo:** https://gabcrrstt.github.io/diario-oficial-ro/

![Tela principal](docs/screenshot-desktop.png)

<img src="docs/screenshot-mobile.png" alt="Versão mobile" width="260">

## 📌 Sobre

Diários oficiais são PDFs longos, difíceis de pesquisar. O [Querido Diário](https://queridodiario.ok.org.br/) (Open Knowledge Brasil) coleta e indexa esses diários; este projeto usa a API pública dele para montar uma busca simples e feeds por tema para Rondônia.

**Cobertura real (verificada pela API em 24/12/2026):** a API lista 41 municípios de RO (`territory_id` começando em 11), mas **só Jaru (1100114) tem diários disponíveis** (1399 diários; o mais recente é de 02/06/2026). Porto Velho, Ariquemes, Vilhena, Ji-Paraná e os demais retornaram 0 diários ou erro. Por isso o site hoje cobre apenas Jaru e mostra a data do diário mais recente. A tabela de cobertura é refeita a cada execução, então novas cidades entram sozinhas quando a API passar a tê-las.

A API antiga (`api.queridodiario.ok.org.br`) recusa conexões TLS; o projeto usa o endereço atual, `api.queridodiario.org.br`.

## ✨ Funcionalidades

- Busca no navegador (TF-IDF próprio, sem acento, termos por prefixo) nos trechos e resumos.
- Filtros por cidade, intervalo de datas e tema (licitação, nomeação, saúde, educação, obras).
- Resumo curto por diário, **sempre marcado como automático**, com link para o PDF original.
- Um feed RSS por tema (`docs/rss/*.xml`).
- Atualização diária por GitHub Actions; se a API falhar, os últimos dados bons são mantidos e o site mostra "atualizado em".

## 🏗 Arquitetura

```mermaid
flowchart LR
  A[Querido Diário API] --> B[diario.build]
  B --> C[tags por palavra-chave]
  B --> D[resumo: GitHub Models<br/>ou extrativo]
  C & D --> E[docs/data/index.json + rss/*.xml]
  E --> F[GitHub Pages]
  F --> G[busca no navegador]
```

Resumos: `openai/gpt-4o-mini` via `https://models.github.ai/inference` com o `GITHUB_TOKEN` do workflow (`permissions: models: read`). No máximo 30 chamadas por execução, 5 s entre elas, com cache em `docs/data/summaries.json`: um diário com resumo de IA não é resumido de novo. Se a chamada falha ou retorna 429, o diário recebe um resumo extrativo (frases do próprio texto), marcado como tal.

**Estado atual:** nas execuções do Actions, a resposta do endpoint de modelos não veio em JSON (erro `JSONDecodeError` registrado no log), então todos os 52 resumos no site são extrativos. O caminho de IA está implementado e testado com um cliente simulado, mas não foi confirmado ao vivo.

## 🛠 Tecnologias

Python 3.12 (apenas biblioteca padrão em produção), pytest, ruff, HTML/CSS/JS puro, GitHub Actions e Pages.

## ▶ Como rodar

```bash
python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"
USE_AI=0 PYTHONPATH=src .venv/bin/python -m diario.build   # leva vários minutos: a API é lenta
python3 -m http.server -d docs 8000 --bind 127.0.0.1
```

Para testar a IA localmente, exporte `GITHUB_TOKEN` (veja `.env.example`).

## 🧪 Testes

```bash
.venv/bin/ruff check . && .venv/bin/pytest -q
```

16 testes: limpeza e parsing de trechos, junção de buscas, tags, resumo extrativo, cache e fallback do resumo de IA (429, falha, limite por execução) e RSS. Usam uma fixture salva de uma resposta real da API.

## 📂 Estrutura

```
src/diario/   api.py parse.py tags.py summarize.py rss.py build.py
tests/        test_diario.py, fixtures/
docs/         site estático + data/ (JSON) + rss/
.github/      ci.yml, daily.yml
```

## 🗺 Próximos passos

- Confirmar o resumo por IA ao vivo (hoje cai no fallback extrativo).
- Melhorar as tags: palavras-chave geram falsos positivos (um mesmo diário pode receber vários temas).
- Cobrir mais cidades quando o Querido Diário passar a coletá-las.
- Feeds por palavra-chave livre (hoje são por tema) e alertas por e-mail.

## 📜 Fontes e avisos

Dados: [Querido Diário](https://queridodiario.ok.org.br/) / [API](https://api.queridodiario.org.br/docs), publicados como dados abertos pelo projeto (código sob MIT). Os resumos são automáticos e podem errar; confira sempre o diário original.

## 👩‍💻 Autora

Gabrielly Cristine · [Portfólio](https://gabcrrstt.github.io/) · [GitHub](https://github.com/gabcrrstt)

<details><summary>English summary</summary>

Search, filters and per-topic RSS feeds over Rondônia (Brazil) municipal gazettes, built on the public Querido Diário API. A daily GitHub Actions job fetches excerpts, tags them by topic, adds a short automatic summary (GitHub Models gpt-4o-mini with cache, extractive fallback; currently all summaries are extractive) and publishes a static site. Of the 41 RO cities the API lists, only Jaru currently has gazettes.
</details>
