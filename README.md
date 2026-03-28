# Conversational BI Agent

Natural language analytics over 33M+ Instacart orders. Ask a question, get SQL, a chart, and an AI-generated insight — streamed in real time.

## Architecture

```
User Question
     │
     ▼
React Chat UI  (Vite · TypeScript · Tailwind CSS v4 · Recharts · Zustand)
     │  SSE stream via fetch + ReadableStream
     ▼
FastAPI Backend  (Python 3.12)
     │
     ├── Layer 1: Input Guard        regex blocks SQL/prompt injection pre-LLM
     ├── Layer 2: Prompt Armor       user input wrapped in XML tags, treated as data
     │
     ├── Groq LLM  (Llama 3.3 70B, temperature=0, JSON mode)
     │             self-correction retry loop up to 3 attempts
     │
     ├── Layer 3: SQL Guard          AST validation · keyword blocklist · table allowlist
     ├── Layer 4: Row Limit          SELECT * FROM (...) LIMIT 500
     ├── Layer 5: Read-Only DB       DuckDB read_only=True  ← mathematically prevents writes
     ├── Layer 6: Timeout Sandbox    asyncio.wait_for 30 s
     │
     ├── Chart Recommender           overrides LLM chart type based on data shape
     ├── Insight Generator           1-2 sentence LLM observation (temperature=0.3)
     └── Query Cache                 in-memory · MD5 key · 30 min TTL · 100 entries
     │
     ▼
SSE events:  status → sql → result → chart → insight → done
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, DuckDB 1.5, Groq API (OpenAI-compatible) |
| LLM | Llama 3.3 70B via Groq (`llama-3.3-70b-versatile`) |
| Frontend | React 19, Vite, TypeScript, Tailwind CSS v4, Recharts, Zustand |
| Package managers | uv (Python), npm (Node) |

## Features

- **Natural language → SQL → chart** streamed via SSE with stage indicators
- **5 chart types**: bar, line, pie, number (stat card), table — auto-selected by data shape
- **AI insights**: 1-2 sentence observation generated after each result
- **Query cache**: repeated questions answered instantly, no LLM call
- **Export**: Download CSV from any table, Download PNG from any chart
- **Execution time**: "Completed in 245ms · 10 rows" shown on every result
- **Dark mode**: toggle in header, persisted to localStorage
- **Conversation memory**: last 5 turns passed to LLM for follow-up questions
- **Multi-step queries**: CTE-based answers for correlation and comparison questions
- **Self-correction**: failed SQL is fed back to LLM with the error for regeneration

## Prerequisites

- Python 3.12+ with [uv](https://docs.astral.sh/uv/)
- Node.js 20+
- Groq API key — free at [console.groq.com](https://console.groq.com)

## Setup

### 1. Dataset

Download the [Instacart Market Basket Analysis](https://www.kaggle.com/datasets/psparks/instacart-market-basket-analysis) dataset from Kaggle and place the 6 CSV files in `backend/data/`:

```
backend/data/
  aisles.csv
  departments.csv
  products.csv
  orders.csv
  order_products__prior.csv
  order_products__train.csv
```

### 2. Backend

```bash
cd backend
cp .env.example .env          # then set LLM_API_KEY=gsk_...
uv sync
uv run python -m app.db.loader          # load CSVs into DuckDB (one-time, ~2 min)
uv run uvicorn app.main:app --reload --port 8000
```

### 3. Frontend

```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173
```

## Environment Variables

```bash
# backend/.env
LLM_API_KEY=gsk_xxxxxxxxxxxx
LLM_BASE_URL=https://api.groq.com/openai/v1
LLM_MODEL=llama-3.3-70b-versatile

DB_PATH=./data/instacart.duckdb
QUERY_TIMEOUT_SECONDS=30
MAX_RESULT_ROWS=500
CORS_ORIGINS=["http://localhost:5173"]
```

## Example Questions

| Question | Chart type |
|----------|-----------|
| Top 10 most ordered products | Bar |
| Orders by hour of day | Line |
| Reorder rate by department | Bar |
| Average basket size per order | Number |
| Most popular aisles in produce | Bar |
| Order patterns by day of week | Line |
| Top 5 products in pie chart | Pie |
| Compare weekend vs weekday ordering patterns | Bar |
| Aisles with highest reorder rate — with cart position | Table (CTE) |
| How many total orders are there? | Number |
| What is the total revenue? | Correctly rejected — no price data |

## Running Tests

```bash
cd backend
uv run pytest -v        # 55 tests across 4 modules
```

## Security

| Layer | Where | What it does |
|-------|-------|-------------|
| Input Guard | pre-LLM | Regex blocks SQL injection and prompt injection patterns |
| Prompt Armor | system prompt | User input wrapped in `<user_question>` XML tags |
| SQL Guard | post-LLM | Validates AST: SELECT-only, table allowlist, keyword blocklist, depth limit |
| Row Limit | executor | Wraps every query: `SELECT * FROM (...) LIMIT 500` |
| Read-Only DB | DuckDB | `read_only=True` — any write throws at the database level |
| Timeout | executor | `asyncio.wait_for(30s)` prevents resource exhaustion |

## Known Limitations

- **No price data** — revenue/spending questions are rejected
- **No absolute dates** — `days_since_prior_order` is relative, not calendar dates
- **In-memory state** — session history and query cache reset on server restart
- **Groq free tier** — 100K tokens/day on `llama-3.3-70b-versatile`; switch to `llama-3.1-8b-instant` (500K/day) if rate-limited
- **Multi-CTE false positive** — SQL Guard misidentifies the second CTE name as an unknown table (known bug, does not affect single-CTE queries)
