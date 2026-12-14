# Clearwater Quote Builder

Quote tool for Clearwater Productions, an A/V and event company in Edison, NJ.

You paste a client email or text. A language model turns it into form fields. You check those fields, type the miles yourself, and click **Get quote**. Prices are calculated in Python, not by the model. Each quote is saved with the line items that were charged, so an old quote still makes sense after a price change.

## Architecture

```
Browser (React + Vite, http://localhost:5173)
        |
        |  JSON over HTTP
        v
FastAPI routes (backend/main.py, http://localhost:8000)
        |                         |
        |                         |
        v                         v
pricing.py                    ai_intake.py
deterministic math            reads the message only
(no database, no network)     (never prices, never saves)
        |
        v
db.py  ----------------->  Postgres database "clearwater"
                            quotes
                            quote_line_items
```

`models.py` holds the request shapes shared by the routes and `pricing.py`.

## Setup

From the project root:

```bash
createdb clearwater
psql -d clearwater -f backend/schema.sql
```

`schema.sql` drops and recreates the tables. Don't run it against a database you need to keep.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

The quote form works with no model running. "Fill form from message" needs Ollama on this computer (see below).

```bash
cd backend
uvicorn main:app --reload --port 8000
```

Start uvicorn from `backend/` so `import pricing` finds the files next to `main.py`.

In a second terminal:

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

The frontend calls `VITE_API_URL` when that variable is set, and `http://localhost:8000` when it is not. To point at another API, add `frontend/.env`:

```
VITE_API_URL=http://localhost:8000
```

Restart `npm run dev` after changing it. Vite only reads variables that start with `VITE_`.

## Local model (Ollama)

"Fill form from message" sends the pasted text to Llama running on this computer through [Ollama](https://ollama.com). It does not call OpenAI, and the client message does not leave the machine.

Install Ollama, then in a terminal:

```bash
ollama pull llama3.1
```

`backend/.env` points at it:

```
OLLAMA_URL=http://localhost:11434/api/chat
LLM_MODEL=llama3.1
```

The model is asked for a JSON object. It does not receive the price list. If Ollama is not running, or the call takes longer than 20 seconds, the API returns 502 and the page tells you to fill the form by hand. Restart uvicorn after editing `.env`.

## Tests

Pricing tests do not need Postgres or Ollama. The intake tests replace the model call with a fake.

```bash
source .venv/bin/activate
pytest backend/tests
```

## API

| Method | Path | What it does |
| --- | --- | --- |
| GET | `/health` | `{"status": "ok"}` |
| POST | `/quotes` | Price the form, save the quote and line items, return the quote |
| GET | `/quotes` | Saved quotes, newest first |
| GET | `/quotes/{id}` | One quote plus its stored line items. 404 if missing |
| PATCH | `/quotes/{id}/status` | Set `draft`, `sent`, `accepted`, or `declined`. 404 if missing |
| POST | `/quotes/parse` | Turn message text into form fields. Does not save or price |
