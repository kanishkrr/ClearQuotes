import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from ai_intake import parse_inquiry
from db import delete_quote, ensure_schema, get_quote, list_quotes, save_quote, update_status
from models import ParseRequest, QuoteRequest, StatusUpdate
from pricing import calculate_quote


# prepares the database when the server starts
@asynccontextmanager
async def lifespan(_app):
    ensure_schema()
    yield


app = FastAPI(title="Clearwater Quotes API", lifespan=lifespan)

# comma-separated site addresses allowed to call this API
_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    return {"status": "ok"}


# prices a form and saves the quote
@app.post("/quotes")
def create_quote(req: QuoteRequest):
    result = calculate_quote(req)
    quote_id = save_quote(req, result)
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


# lists saved quotes
@app.get("/quotes")
def read_quotes():
    return list_quotes()


# reads a client message into form fields
@app.post("/quotes/parse")
def parse_client_message(body: ParseRequest):
    try:
        return parse_inquiry(body.text)
    except Exception as exc:
        print(f"parse failed: {exc}")
        raise HTTPException(
            status_code=502,
            detail="Couldn't read that message. Enter the quote by hand.",
        )


# loads one saved quote
@app.get("/quotes/{quote_id}")
def read_quote(quote_id: int):
    quote = get_quote(quote_id)
    if quote is None:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote


# deletes a quote
@app.delete("/quotes/{quote_id}")
def remove_quote(quote_id: int):
    if not delete_quote(quote_id):
        raise HTTPException(status_code=404, detail="Quote not found")
    return {"id": quote_id}


# updates a quote status
@app.patch("/quotes/{quote_id}/status")
def patch_status(quote_id: int, body: StatusUpdate):
    quote = update_status(quote_id, body.status)
    if quote is None:
        raise HTTPException(status_code=404, detail="Quote not found")
    return quote
