# ResolveIQ - AI-powered service desk

An AI-assisted support desk built for the DigiPlus technical assessment. Engineers submit and manage tickets; an autonomous **Investigator agent** analyzes each new ticket using a tool belt over a knowledge base that the AI itself distilled from real ticket history - and every resolved ticket feeds new knowledge back in, so the system improves with use.

## Architecture

```mermaid
flowchart TB
    subgraph bootstrap [One-time bootstrap]
        HF[HuggingFace dataset\n1,000 tickets + comments] --> SEED[Seed script] --> DIST[KB distiller agent] --> KB[(Knowledge base\n70+ articles + embeddings)]
    end

    NT[New ticket] --> API[FastAPI: validate + persist] --> PRE[Pre-checks: embed ticket]
    PRE --> INV[Investigator agent\nchooses its own moves, max 8]
    INV <--> TOOLS[Tool belt:\nsearch_kb / find_similar_tickets /\nread_ticket_comments / check_open_duplicates]
    TOOLS --> KB
    INV --> GATE[Schema gate:\nvalidated JSON, verified citations] --> UI[Engineer UI:\nanalysis + live decision trace]
    UI --> RES[Resolve ticket] -->|resolution distilled\ninto new KB article| KB
    COP[Copilot chat agent\nsame tools + write actions] <--> TOOLS
    INV -.->|on failure| FB[Fallback triage:\nsingle structured call]
```

**The core loop:** raw ticket history goes in, the AI distills it into a searchable knowledge base, new tickets are answered from that knowledge, and resolutions flow back in. The system is measurably smarter after every resolved ticket.

## Setup and run

Prerequisites: Python 3.11+, Node 18+, an OpenAI API key.

### Backend

```
cd backend
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt        # Windows
# source .venv/bin/activate && pip install -r requirements.txt   # macOS/Linux

copy .env.example .env      # then put your OpenAI key in .env

.venv\Scripts\python -m app.seed      # download dataset, seed DB, embed, distill KB (~2 min, needs the key)
.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

API docs are auto-generated at http://localhost:8000/docs.

### Frontend

```
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

### Optional

```
python -m app.eval --n 50       # measure triage accuracy against dataset labels
python -m app.seed --no-ai      # seed without AI (app still fully usable for ticket management)
```

## AI configuration

| Purpose | Model | Mechanism |
|---|---|---|
| Investigator agent, copilot, distiller, triage | `gpt-4o-mini` | function calling + structured outputs |
| Semantic search (KB, similar tickets, duplicates) | `text-embedding-3-small` | cosine similarity in NumPy |

Set `OPENAI_API_KEY` in `backend/.env` (see `.env.example`). Models can be overridden with `CHAT_MODEL` / `EMBED_MODEL`.

No agent framework is used. Each agent is a system prompt, a set of tool definitions, and a ~15-line loop in plain Python (`backend/app/ai/investigator.py`). At this scale a framework would only hide the control flow; the two primitives that matter - function calling and structured outputs - come straight from the OpenAI SDK.

## How the AI is used (and why it is not a "prompt call")

1. **The Investigator agent** (`ai/investigator.py`) - runs on every new ticket. It gets a tool belt (semantic KB search, similar-ticket search, reading old work notes, duplicate check) and decides its own investigation path per ticket; simple tickets take 2 moves, odd ones up to 8. Autonomy is fenced: a hard move cap, a strict output schema (their 8 categories, P1-P4, confidence bounds), and citation verification - the agent can only cite KB articles it actually retrieved during the run. Every step is persisted and streamed to the UI live (SSE), so the analysis is auditable.
2. **The KB distiller** (`ai/distiller.py`) - the dataset contains tickets and procedural comments but no solution articles, so the AI writes the knowledge base itself: it reads batches of resolved tickets per category, merges duplicates, and produces symptom / root cause / fix-steps articles with source ticket ids for provenance.
3. **The learning loop** - when an engineer resolves a ticket, the resolution is distilled into a new KB article automatically. The next similar ticket finds it.
4. **The copilot chat agent** (`ai/copilot.py`) - embedded on the ticket page with the same tool belt plus write actions (`update_priority`, `add_note`). It answers from real database queries and can act; every action is recorded as an auditable comment.
5. **Embedding search** (`ai/vectors.py`) - meaning-based retrieval powers KB search, similar tickets, and duplicate detection. Brute-force NumPy cosine similarity: at ~1k rows this is faster than the overhead of a vector database and one less dependency.
6. **Reliability** - AI failure never blocks ticket creation. Agent errors degrade to a single-call structured triage ("fallback" badge in the UI); no API key at all degrades to plain ticket management with an explicit banner. Low confidence or zero citations are flagged as "needs human judgment" instead of being presented confidently.

## Dataset usage

All five tables of [mindweave/help-desk-tickets](https://huggingface.co/datasets/mindweave/help-desk-tickets) are used:

- `tickets.csv` - seeded as 1,000 historical tickets: searchable history, demo data, and ground-truth labels for evaluation
- `categories.csv` - the app's category vocabulary (enforced in the agent's output schema)
- `comments.csv` - work notes; raw material for KB distillation and readable by the agent's `read_ticket_comments` tool
- `agents.csv` - assignee names
- `sla_breaches.csv` - SLA breach rates per priority on the analytics page

CSVs are cached in `backend/data/` after first download.

## Evaluation

`python -m app.eval` hides the dataset's ground-truth labels, classifies tickets with the model, and scores the results:

| Metric | Result (n=50) |
|---|---|
| Category accuracy | see below |
| Priority accuracy | see below |

Note: inspection shows the synthetic dataset's category labels are partly noisy (e.g. an Okta sign-in ticket labeled "Printers & Devices"), which caps achievable accuracy; the confusion table printed by the eval makes this visible.

## Assumptions and known limitations

- Single-user tool: no authentication or roles (out of scope for 3.5h; would add JWT + per-role permissions first).
- SQLite + in-process embeddings suit the assessment scale; beyond ~50k tickets I would move to Postgres + pgvector.
- The copilot is synchronous (no token streaming) to keep the loop simple; SSE streaming exists for the investigation feed.
- Agent analysis costs ~6-8 model calls per ticket (a few cents per hundred tickets with gpt-4o-mini); a production system would cache and batch.
- Dataset labels are synthetic and partly noisy; the eval reports this rather than hiding it.
- `.env` is git-ignored; the grader must supply their own OpenAI key.

## What I would add with more time

Token streaming for the copilot, SLA breach *prediction* per open ticket, auth, Dockerfile + compose, pytest suite around the schema gate and status transitions, and clustering-based dedup in the distiller instead of per-category batching.
