import math
from fastapi import FastAPI
from pydantic import BaseModel

app = FastAPI()

PRICES = {"speaker_pair": 200, "subwoofer": 150, "uplight":25, "labor_hour": 100}

class QuoteRequest(BaseModel):
  client_name: str
  headcount: int
  event_type: str
  hours: int

@app.get("/health")
def health():
  return {"status": "ok"}

@app.get("/")
def home():
  return {"message": "Clearwater quotes API"}

@app.get("/about")
def about():
  return {"company": "Clearwater Production LLC", "events": 250}

@app.post("/quotes")
def create_quote(req: QuoteRequest):
  
  speakers_pair = math.ceil(req.headcount / 125)

  subs = 0 if req.event_type == "corporate" else 2

  uplights = math.ceil(req.headcount / 8)

  gear_cost = (speakers_pair * PRICES["speaker_pair"] + subs * PRICES["subwoofer"] + uplights * PRICES["uplight"])
  labor_cost = req.hours * PRICES["labor_hour"]

  return {
    "client": req.client_name, 
    "gear": {"speaker_pairs": speakers_pair, "subwoofers": subs, "uplights": uplights}, 
    "gear_cost": gear_cost, 
    "labor_cost": labor_cost, 
    "total_cost": gear_cost + labor_cost
  }