from datetime import date, timedelta

import pytest
from pydantic import ValidationError

from models import QuoteRequest
from pricing import calculate_quote, get_moving_head_count, get_technicians, get_uplight_count


def _quote(**overrides):
    """A valid request. Tests override only the field they care about."""
    fields = {
        "client_name": "Test Client",
        "event_date": date.today(),
        "headcount": 100,
        "hours": 5,
        "uplight_count": 0,
        "moving_head_count": 0,
        "video_wall": "none",
        "distance_miles": 0,
    }
    fields.update(overrides)
    return QuoteRequest(**fields)


def _line(result, item_name):
    for line in result["line_items"]:
        if line["item"] == item_name:
            return line
    return None


def _qty(result, item_name):
    line = _line(result, item_name)
    if line is None:
        return 0
    return line["qty"]


def _cost(result, item_name):
    line = _line(result, item_name)
    if line is None:
        return 0
    return line["cost"]


# checks the sample quote for 300 guests
def test_example_300_guests():
    result = calculate_quote(_quote(
        headcount=300,
        hours=6,
        uplight_count=40,
        moving_head_count=2,
        video_wall="8x12",
        distance_miles=30,
    ))

    assert result["line_items"] == [
        {"item": "Speaker pair", "qty": 2, "cost": 400},
        {"item": "Subwoofer pair", "qty": 1, "cost": 300},
        {"item": "Uplight", "qty": 40, "cost": 600},
        {"item": "Moving head", "qty": 2, "cost": 300},
        {"item": "Video wall 8x12", "qty": 1, "cost": 1750},
        {"item": "Truck (30 mi from Edison)", "qty": 1, "cost": 280},
    ]
    assert result["equipment_cost"] == 3630
    assert result["total_items"] == 9.5
    assert result["technicians"] == 4
    assert result["labor_cost"] == 1300
    assert result["total_cost"] == 4930


# checks speaker counts at each guest tier
def test_sound_tier_boundaries():
    cases = [
        (100, 1, 0),
        (101, 1, 1),
        (250, 1, 1),
        (251, 2, 1),
        (400, 2, 1),
        (401, 2, 2),
        (550, 2, 2),
        (551, 3, 2),
    ]
    for headcount, speaker_pairs, sub_pairs in cases:
        result = calculate_quote(_quote(headcount=headcount))
        assert _qty(result, "Speaker pair") == speaker_pairs, headcount
        assert _qty(result, "Subwoofer pair") == sub_pairs, headcount


# scales lights when the client gave no count
def test_uplight_and_moving_head_scale_when_unspecified():
    small = calculate_quote(_quote(headcount=80, uplight_count=None, moving_head_count=None))
    mid = calculate_quote(_quote(headcount=200, uplight_count=None, moving_head_count=None))
    large = calculate_quote(_quote(headcount=300, uplight_count=None, moving_head_count=None))

    assert _qty(small, "Uplight") == 20
    assert _qty(small, "Moving head") == 2
    assert _qty(mid, "Uplight") == 30
    assert _qty(mid, "Moving head") == 4
    assert _qty(large, "Uplight") == 40
    assert _qty(large, "Moving head") == 6
    assert _cost(mid, "Uplight") == 450
    assert _cost(mid, "Moving head") == 600


# checks the light counts at the step boundaries
def test_scale_steps():
    assert get_uplight_count(100) == 20
    assert get_uplight_count(125) == 25
    assert get_uplight_count(300) == 40
    assert get_moving_head_count(149) == 2
    assert get_moving_head_count(150) == 2
    assert get_moving_head_count(187) == 2
    assert get_moving_head_count(188) == 4
    assert get_moving_head_count(262) == 4
    assert get_moving_head_count(263) == 6


# keeps a typed count and evens moving heads
def test_specified_counts_are_kept_and_moving_heads_stay_even():
    result = calculate_quote(_quote(headcount=200, uplight_count=7, moving_head_count=5))
    assert _qty(result, "Uplight") == 7
    assert _cost(result, "Uplight") == 105
    assert _qty(result, "Moving head") == 6
    assert _cost(result, "Moving head") == 900

    none = calculate_quote(_quote(uplight_count=0, moving_head_count=0))
    assert _qty(none, "Uplight") == 0
    assert _qty(none, "Moving head") == 0


# rejects an event date in the past
def test_event_date_cannot_be_in_the_past():
    with pytest.raises(ValidationError):
        _quote(event_date=date.today() - timedelta(days=1))
    _quote(event_date=date.today())


# always uses at least one technician
def test_minimum_one_technician():
    result = calculate_quote(_quote(headcount=10, uplight_count=0, moving_head_count=0))
    assert result["total_items"] == 1
    assert result["technicians"] == 1
    assert get_technicians(0) == 1


# charges the base labor rate under five hours
def test_hours_under_five_still_charge_the_base():
    short = calculate_quote(_quote(headcount=80, hours=1))
    full_base = calculate_quote(_quote(headcount=80, hours=5))
    assert short["technicians"] == 1
    assert short["labor_cost"] == 250
    assert short["labor_cost"] == full_base["labor_cost"]


# leaves off the truck fee without a video wall
def test_no_truck_without_a_video_wall():
    result = calculate_quote(_quote(headcount=200, video_wall="none", distance_miles=30))
    for line in result["line_items"]:
        assert not line["item"].startswith("Truck")
