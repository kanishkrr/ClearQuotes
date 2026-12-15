import math

from models import QuoteRequest


SPEAKER_PAIR_PRICE = 200
SUB_PAIR_PRICE = 300
MOVING_HEAD_PRICE = 150
UPLIGHT_PRICE = 15
VIDEO_WALL_PRICES = {"16x9": 2500, "8x12": 1750}
TRUCK_BASE_FEE = 250
TRUCK_PER_MILE = 1

ITEMS_PER_TECH = 2.5
TECH_BASE_RATE = 250
TECH_BASE_HOURS = 5
TECH_OVERTIME_RATE = 75

SPEAKER_PAIR_ITEMS = 1
SUB_PAIR_ITEMS = 1.5
MOVING_HEAD_ITEMS = 0.5
UPLIGHTS_PER_ITEM = 20
VIDEO_WALL_ITEMS = 3


# picks speakers and subs for a headcount
def get_sound_package(headcount: int) -> tuple[int, int]:
    """Return (speaker_pairs, sub_pairs) based on headcount. Same for every event type."""
    if headcount > 550:
        return 3, 2
    if headcount > 400:
        return 2, 2
    if headcount > 250:
        return 2, 1
    if headcount > 100:
        return 1, 1
    return 1, 0


def round_to_step(value: float, step: int) -> int:
    """Nearest increment of `step`. A tie rounds up (22.5 up to the next 5)."""
    return int(step * math.floor(value / step + 0.5))


def snap_even(count: int) -> int:
    """Moving heads are hung in pairs, so an odd count moves up to the next even number."""
    if count % 2 == 0:
        return count
    return count + 1


# scales uplights from the headcount
def get_uplight_count(headcount: int) -> int:
    """20 uplights at 100 guests or fewer, 40 at 300+, linear in between, in steps of 5."""
    if headcount <= 100:
        return 20
    if headcount >= 300:
        return 40
    fraction = (headcount - 100) / (300 - 100)
    return round_to_step(20 + fraction * 20, 5)


# scales moving heads from the headcount
def get_moving_head_count(headcount: int) -> int:
    """2 lights at 150 guests or fewer, 6 at 300+, and steps of 2 in between."""
    if headcount <= 150:
        return 2
    if headcount >= 300:
        return 6
    fraction = (headcount - 150) / (300 - 150)
    return round_to_step(2 + fraction * 4, 2)


def get_technicians(total_items: float) -> int:
    """One tech per 2.5 items, rounded up. Always at least 1."""
    return max(1, math.ceil(total_items / ITEMS_PER_TECH))


# prices labor from technicians and hours
def get_labor_cost(techs: int, hours: int) -> int:
    """Each tech: $250 for the first 5 hours, then $75 per extra hour."""
    extra_hours = max(0, hours - TECH_BASE_HOURS)
    return techs * (TECH_BASE_RATE + extra_hours * TECH_OVERTIME_RATE)


# builds the line items and totals
def calculate_quote(req: QuoteRequest) -> dict:
    """Turn a form into line items and totals. No database and no network, so tests can call it alone."""
    line_items = []
    total_items = 0

    speaker_pairs, sub_pairs = get_sound_package(req.headcount)
    line_items.append({"item": "Speaker pair", "qty": speaker_pairs, "cost": speaker_pairs * SPEAKER_PAIR_PRICE})
    total_items += speaker_pairs * SPEAKER_PAIR_ITEMS
    if sub_pairs > 0:
        line_items.append({"item": "Subwoofer pair", "qty": sub_pairs, "cost": sub_pairs * SUB_PAIR_PRICE})
        total_items += sub_pairs * SUB_PAIR_ITEMS

    uplights = req.uplight_count
    if uplights is None:
        uplights = get_uplight_count(req.headcount)
    if uplights > 0:
        line_items.append({"item": "Uplight", "qty": uplights, "cost": uplights * UPLIGHT_PRICE})
        total_items += math.ceil(uplights / UPLIGHTS_PER_ITEM)

    moving_heads = req.moving_head_count
    if moving_heads is None:
        moving_heads = get_moving_head_count(req.headcount)
    moving_heads = snap_even(moving_heads)
    if moving_heads > 0:
        line_items.append({"item": "Moving head", "qty": moving_heads,
                           "cost": moving_heads * MOVING_HEAD_PRICE})
        total_items += moving_heads * MOVING_HEAD_ITEMS

    if req.video_wall != "none":
        line_items.append({"item": f"Video wall {req.video_wall}", "qty": 1, "cost": VIDEO_WALL_PRICES[req.video_wall]})
        total_items += VIDEO_WALL_ITEMS
        truck_cost = TRUCK_BASE_FEE + round(req.distance_miles * TRUCK_PER_MILE)
        line_items.append({"item": f"Truck ({req.distance_miles:g} mi from Edison)", "qty": 1, "cost": truck_cost})

    equipment_cost = sum(li["cost"] for li in line_items)
    techs = get_technicians(total_items)
    labor_cost = get_labor_cost(techs, req.hours)

    return {
        "line_items": line_items,
        "total_items": total_items,
        "technicians": techs,
        "equipment_cost": equipment_cost,
        "labor_cost": labor_cost,
        "total_cost": equipment_cost + labor_cost,
    }
