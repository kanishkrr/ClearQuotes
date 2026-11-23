import math
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

import psycopg
from psycopg.rows import dict_row

from fastapi.middleware.cors import CORSMiddleware      # top of file
DB = "dbname=clearwater"

app = FastAPI(title="Clearwater Quotes API")

app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"], allow_headers=["*"])


# ---------- PRICES (all in dollars) ----------
SPEAKER_PAIR_PRICE = 200
SUB_PAIR_PRICE = 300
MOVING_HEAD_PAIR_PRICE = 250
UPLIGHT_PRICE = 15
VIDEO_WALL_PRICES = {"16x9": 2500, "8x12": 1750}
TRUCK_BASE_FEE = 250
TRUCK_PER_MILE = 1          # dollars per mile from Edison, NJ

# ---------- LABOR ----------
ITEMS_PER_TECH = 2.5        # one technician per 2.5 items
TECH_BASE_RATE = 250        # covers the first 5 hours
TECH_BASE_HOURS = 5
TECH_OVERTIME_RATE = 75     # per tech, per hour past 5

# ---------- ITEM WEIGHTS (how much setup work each thing is) ----------
SPEAKER_PAIR_ITEMS = 1
SUB_PAIR_ITEMS = 1.5
MOVING_HEAD_PAIR_ITEMS = 1  # assumption: 1 item per pair
UPLIGHTS_PER_ITEM = 20      # every 20 uplights = 1 item
VIDEO_WALL_ITEMS = 3


# ---------- WHAT THE CLIENT SENDS ----------
class QuoteRequest(BaseModel):
    client_name: str
    headcount: int = Field(gt=0)                       # must be > 0
    hours: int = Field(default=5, ge=1)                # event length, at least 1
    include_uplights: bool = True
    moving_head_pairs: int = Field(default=0, ge=0)    # can't be negative
    video_wall: Literal["none", "16x9", "8x12"] = "none"
    distance_miles: float = Field(default=0, ge=0)     # from Edison, NJ (only used for video wall)


# ---------- HELPER FUNCTIONS (one job each) ----------
def get_sound_package(headcount: int) -> tuple[int, int]:
    """Return (speaker_pairs, sub_pairs) based on headcount. Same for every event type."""
    if headcount > 550:
        return 3, 2     # 6 speakers, 4 subs
    if headcount > 400:
        return 2, 2     # 4 speakers, 4 subs
    if headcount > 250:
        return 2, 1     # 4 speakers, 2 subs
    if headcount > 100:
        return 1, 1     # 2 speakers, 2 subs
    return 1, 0         # 2 speakers, no subs


def get_uplight_count(headcount: int) -> int:
    """10 uplights at 75 guests or fewer, 40 at 350+, scaled evenly in between."""
    if headcount <= 75:
        return 10
    if headcount >= 350:
        return 40
    fraction = (headcount - 75) / (350 - 75)    # how far between 75 and 350 (0.0 to 1.0)
    return round(10 + fraction * 30)


def get_technicians(total_items: float) -> int:
    """One tech per 2.5 items, rounded up. Always at least 1."""
    return max(1, math.ceil(total_items / ITEMS_PER_TECH))


def get_labor_cost(techs: int, hours: int) -> int:
    """Each tech: $250 for the first 5 hours, then $75 per extra hour."""
    extra_hours = max(0, hours - TECH_BASE_HOURS)
    return techs * (TECH_BASE_RATE + extra_hours * TECH_OVERTIME_RATE)


# ---------- ROUTES ----------
@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/quotes")
def create_quote(req: QuoteRequest):
    line_items = []      # each piece of gear/fee that goes on the quote
    total_items = 0      # setup workload, used to figure out techs

    # 1. sound (always included)
    speaker_pairs, sub_pairs = get_sound_package(req.headcount)
    line_items.append({"item": "Speaker pair", "qty": speaker_pairs, "cost": speaker_pairs * SPEAKER_PAIR_PRICE})
    total_items += speaker_pairs * SPEAKER_PAIR_ITEMS
    if sub_pairs > 0:
        line_items.append({"item": "Subwoofer pair", "qty": sub_pairs, "cost": sub_pairs * SUB_PAIR_PRICE})
        total_items += sub_pairs * SUB_PAIR_ITEMS

    # 2. uplights (optional, scaled to headcount)
    if req.include_uplights:
        uplights = get_uplight_count(req.headcount)
        line_items.append({"item": "Uplight", "qty": uplights, "cost": uplights * UPLIGHT_PRICE})
        total_items += math.ceil(uplights / UPLIGHTS_PER_ITEM)   # partial set of 20 still counts as 1

    # 3. moving heads (optional)
    if req.moving_head_pairs > 0:
        line_items.append({"item": "Moving head pair", "qty": req.moving_head_pairs,
                           "cost": req.moving_head_pairs * MOVING_HEAD_PAIR_PRICE})
        total_items += req.moving_head_pairs * MOVING_HEAD_PAIR_ITEMS

    # 4. video wall (optional) + required truck
    if req.video_wall != "none":
        line_items.append({"item": f"Video wall {req.video_wall}", "qty": 1, "cost": VIDEO_WALL_PRICES[req.video_wall]})
        total_items += VIDEO_WALL_ITEMS
        truck_cost = TRUCK_BASE_FEE + round(req.distance_miles * TRUCK_PER_MILE)
        line_items.append({"item": f"Truck ({req.distance_miles:g} mi from Edison)", "qty": 1, "cost": truck_cost})

    # 5. totals
    equipment_cost = sum(li["cost"] for li in line_items)
    techs = get_technicians(total_items)
    labor_cost = get_labor_cost(techs, req.hours)

    with psycopg.connect(DB) as conn:
        with conn.cursor() as cur: 
            cur.execute(
                """INSERT INTO quotes (client_name, headcount, equipment_cost, labor_cost, total_cost)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """, 
                (req.client_name, req.headcount, equipment_cost, labor_cost,
                 equipment_cost + labor_cost),
            )
            quote_id = cur.fetchone()[0] #grabs id
        conn.commit()

    return {
        "id": quote_id,
        "client": req.client_name,
        "line_items": line_items,
        "total_items": total_items,
        "technicians": techs,
        "equipment_cost": equipment_cost,
        "labor_cost": labor_cost,
        "total_cost": equipment_cost + labor_cost,
    }

@app.get("/quotes")
def list_quotes():
    with psycopg.connect(DB) as conn:
        with conn.cursor(row_factory=dict_row) as cur: #rows come back as dicts not tuples
            cur.execute("SELECT * FROM quotes ORDER BY created_at DESC") #newest first
            return cur.fetchall()