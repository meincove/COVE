# Cove

An AI shopping assistant for fashion. A shopper describes what they need ("a black hoodie under €80") and Cove finds products, builds outfits and takes them through cart and checkout.

Built by Shivam Sen Gupta (AI core, backend, APIs) and Adarsh Mehta (design, frontend, 3D).

## How it fits together

```mermaid
flowchart LR
  Shopper --> FE["frontend/<br>Next.js"]
  FE -->|"chat, streamed"| AI["cove-ai-core/<br>FastAPI: agents, search, verifier"]
  FE -->|"catalogue, orders, checkout"| BE["backend/<br>Django REST"]
  AI -->|"cart, checkout, orders"| BE
  AI --> DB[("PostgreSQL + pgvector")]
  BE --> DB
  AI --> LLM["OpenRouter"]
  BE --> Stripe
  FE --> Clerk
```

- **Search** combines PostgreSQL full-text search with vector search, over 1,933 synthetic product variants.
- **A verifier** checks prices and sizes in an answer against the catalogue.
- **Identity** for orders comes only from a verified sign-in token, including when the assistant looks them up.
- **Checkout** is hosted by Stripe. The server sets every price, and stock is reserved until the shopper pays or the session expires.

[docs/DECISION_LOG.md](docs/DECISION_LOG.md) explains why.

## Run it locally

You need Python 3.11, Node 20 or newer, PostgreSQL with [pgvector](https://github.com/pgvector/pgvector), and test keys for Clerk, Stripe and OpenRouter. Copy each `.env.example` first (`frontend/.env.example` to `.env.local`, the others to `.env`) and fill it in.

```bash
# 1. Backend, http://localhost:8001
cd backend
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py load_catalog --file data/productVariantsFlat_final.json
python manage.py runserver 8001

# 2. AI core, http://localhost:8000 (new terminal)
cd cove-ai-core
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python scripts/generate_embeddings.py                # builds the search index
python -m app.ingest --embed-missing                 # adds shop policies
uvicorn app.main:app --port 8000

# 3. Frontend, http://localhost:3000 (new terminal)
cd frontend
npm ci
npm run dev
```

To complete test orders, forward Stripe events with `stripe listen --forward-to localhost:8001/api/payments/webhook/` and put the secret it prints in `backend/.env`.

## Deploy

[render.yaml](render.yaml) sets up both Python services on Render: **New > Blueprint**, pick this repository, and fill in the values it asks for. The frontend runs on Vercel and needs every variable in `frontend/.env.example`: the backend's Render address wherever it says port 8001, the AI core's for `AI_CORE_URL`, and the same `SERVICE_KEY` as the two services. If the AI core's first build fails because the database tables are missing, the backend was still creating them: deploy the AI core again.

## Tests

```bash
cd backend && python manage.py test payments orders catalog
cd cove-ai-core && python -m pytest tests/unit
```

## Status

Being prepared for a public demo. The partner dashboard is read-only until partner accounts have their own sign-in.
