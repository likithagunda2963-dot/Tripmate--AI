# TripMate AI — Intelligent Multi-Agent Travel Planner

**TripMate AI** is a modern, full-stack, responsive AI travel planning web application powered by **FastAPI**, **LangGraph**, **LangChain**, **Groq LLM**, **AviationStack**, **Tavily Search**, and **PostgreSQL checkpointing** — with a seamless built-in **Demo Mode** that works out of the box with zero API keys.

---

## Features

- **Natural Language + Structured Planning** — Describe your trip in plain English (e.g., *"Plan a 5-day trip from Hyderabad to Goa for 2 people with a budget of ₹50,000. I like beaches, adventure activities and local food."*) or fine-tune every structured field.
- **6 Specialised LangGraph AI Agents** over a shared `TripState`:
  1. **Travel Request Agent** — Parses natural-language input, validates dates/budgets, and structures requirements.
  2. **Flight Agent** — Queries AviationStack for schedules & compares options (with realistic Demo fallback).
  3. **Hotel Agent** — Researches accommodation via Tavily and recommends **Budget**, **Recommended**, and **Premium** tiers.
  4. **Itinerary Agent** — Uses Groq LLM via LangChain to craft Morning / Afternoon / Evening plans with weather backups & food spots.
  5. **Budget Agent** — Calculates Flights, Hotels, Food, Transport, Activities & Miscellaneous costs and flags `Within Budget` / `Slightly Over Budget` / `Significantly Over Budget`.
  6. **Recommendation Agent** — Synthesises the final recommendation, top picks, money-saving tips, and travel advice.
- **Session Persistence & Checkpointing** — Every trip gets a unique `thread_id` persisted in PostgreSQL (or automatic local SQLite fallback). Browse previous sessions in **My Trips** and refine any plan via **Continue Planning**.
- **Premium Responsive UI** — Deep navy, sky blue & purple glassmorphism dashboard with animated multi-agent progress overlay, interactive day filter tabs, Chart.js budget doughnut chart, print-ready layout, and visual **Technical Architecture** page.
- **Graceful Demo Mode** — Automatically activates realistic sample data whenever external API keys are missing or temporarily unavailable. No API keys are ever exposed to the frontend.

---

## Project Structure

```text
tripmate-ai/
├── app/
│   ├── main.py                  # FastAPI server, Jinja2 pages & REST API
│   ├── config.py                # Safe env configuration & Demo Mode detection
│   ├── models.py                # TripState TypedDict & SQLAlchemy session model
│   ├── schemas.py               # Pydantic request/response validation & sanitization
│   ├── agents/
│   │   ├── travel_agent.py      # NL extraction & validation
│   │   ├── flight_agent.py      # AviationStack flight comparison
│   │   ├── hotel_agent.py       # Tavily + LLM hotel tiering
│   │   ├── itinerary_agent.py   # Groq LLM day-by-day itinerary
│   │   ├── budget_agent.py      # Expense breakdown & budget status
│   │   └── recommendation_agent.py
│   ├── workflow/
│   │   └── graph.py             # LangGraph StateGraph orchestrator
│   ├── services/
│   │   ├── llm.py               # ChatGroq / LangChain wrapper
│   │   ├── aviationstack.py     # AviationStack HTTP client
│   │   ├── tavily.py            # Tavily search client
│   │   └── demo_data.py         # Curated Goa/Jaipur/Manali/Kerala + dynamic generator
│   ├── database/
│   │   └── checkpoint.py        # PostgreSQL checkpointer + SQLite fallback
│   ├── templates/
│   │   ├── base.html
│   │   ├── index.html
│   │   ├── planner.html
│   │   ├── results.html
│   │   ├── trips.html
│   │   └── architecture.html
│   └── static/
│       ├── css/style.css
│       └── js/app.js
├── .env.example
├── requirements.txt
├── Dockerfile
├── docker-compose.yml
└── README.md
```

---

## Quick Start (Local Development)

### 1. Create a virtual environment & install dependencies

```bash
cd tripmate-ai
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

### 2. Configure environment variables (optional)

```bash
cp .env.example .env
```

Fill in any keys you have (`GROQ_API_KEY`, `AVIATIONSTACK_API_KEY`, `TAVILY_API_KEY`, `DATABASE_URL`).  
If you leave them blank, TripMate AI runs seamlessly in **Demo Mode** with local SQLite checkpointing!

### 3. Run the application

```bash
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000** in your browser.  
API docs (Swagger UI): **http://localhost:8000/docs**

---

## Quick Start (Docker Compose with PostgreSQL)

```bash
cp .env.example .env
docker compose up --build
```

Services started:
- `app`: FastAPI + TripMate AI at **http://localhost:8000**
- `db`: PostgreSQL 16 with persistent volume `tripmate_pgdata`

Stop services:

```bash
docker compose down
```

---

## REST API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/plan-trip` | Run the 6-agent LangGraph workflow & checkpoint the result |
| `GET`  | `/api/trip/{thread_id}` | Retrieve a saved travel plan by `thread_id` |
| `POST` | `/api/trip/{thread_id}/continue` | Refine an existing checkpointed trip session |
| `GET`  | `/api/trips` | List saved trips (most recent first) |
| `DELETE` | `/api/trip/{thread_id}` | Remove a saved trip session |
| `GET`  | `/api/health` | App health & safe integration modes (never exposes keys) |

### Example Request

```bash
curl -X POST http://localhost:8000/api/plan-trip \
  -H "Content-Type: application/json" \
  -d '{
    "natural_language_query": "Plan a 5-day trip from Hyderabad to Goa for 2 people with a budget of ₹50,000. I like beaches, adventure activities and local food."
  }'
```

---

## Security Practices

- API keys and database credentials are read exclusively on the server via environment variables.
- Input payloads are sanitized and validated with Pydantic before reaching any agent or template.
- Internal tracebacks and secrets are never returned to clients; graceful fallback messages are shown instead.
