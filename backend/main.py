from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ai_intake import parse_inquiry
from db import delete_quote, ensure_schema, get_quote, list_quotes, save_quote, update_status
from models import ParseRequest, QuoteRequest, StatusUpdate
from pricing import calculate_quote


@asynccontextmanager
async def lifespan(_app):
    ensure_schema()
    yield


app = FastAPI(title="Clearwater Quotes API", lifespan=lifespan)

# The React dev server is a different origin (port 5173), so the browser blocks us without this.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/quotes")
def create_quote(req: QuoteRequest):
    result = calculate_quote(req)
    quote_id = save_quote(req, result)
    # Same keys as the original route. "client" stays, even though the column is client_name.
    return {
        "id": quote_id,
        "client": req.client_name,
        "event_date": req.event_date.isoformat(),
        "line_items": result["line_items"],
        "total_items": result["total_items"],
        "technicians": result["technicians"],
        "equipment_cost": result["equipment_cost"],
        "labor_cost": result["labor_cost"],
        "total_cost": result["total_cost"],
    }


@app.get("/quotes")
def read_quotes():
    return list_quotes()


@app.post("/quotes/parse")
def parse_client_message(body: ParseRequest):
    # Does not price and does not save. The person still reviews the form and clicks Get quote.
    try:
        return parse_inquiry(body.text)
    except Exception as exc:
        # The browser only needs a friendly reason. The real error stays in the server terminal.
        print(f"parse failed: {exc}")
        raise HTTPException(
            status_code=502,
            detail="Couldn't read that message. Enter the quote by hand.",
        )


@app.get("/quotes/{quote_id}")
def read_quote(quote_id: int):
    quote = get_quote(quote_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote


@app.delete("/quotes/{quote_id}")
def remove_quote(quote_id: int):
    if not delete_quote(quote_id):
        raise HTTPException(status_code=404, detail="Quote not found")
    return {"id": quote_id}


@app.patch("/quotes/{quote_id}/status")
def patch_status(quote_id: int, body: StatusUpdate):
    quote = update_status(quote_id, body.status)
    if quote is None:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote
