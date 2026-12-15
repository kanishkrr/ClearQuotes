import json
from datetime import date

import pytest

import ai_intake
from ai_intake import parse_inquiry


def _valid_json():
    return json.dumps({
        "client_name": "Priya",
        "event_date": "2026-12-20",
        "headcount": 200,
        "hours": 6,
        "uplight_count": 12,
        "moving_head_count": 5,
        "video_wall": "16x9",
        "location_text": "Princeton",
        "missing_fields": [],
        "notes": "wants fog machine",
    })


# accepts a valid model reply
def test_valid_json_parses(monkeypatch):
    calls = {"count": 0}

    def fake_complete(text):
        calls["count"] += 1
        return _valid_json()

    monkeypatch.setattr(ai_intake, "_complete", fake_complete)
    parsed = parse_inquiry("Priya, 200 guests in Princeton, 7pm-1am")

    assert calls["count"] == 1
    assert parsed.client_name == "Priya"
    assert parsed.event_date == date(2026, 12, 20)
    assert parsed.headcount == 200
    assert parsed.hours == 6
    assert parsed.uplight_count == 12
    assert parsed.moving_head_count == 5
    assert parsed.video_wall == "16x9"
    assert parsed.location_text == "Princeton"
    assert parsed.notes == "wants fog machine"
    assert parsed.missing_fields == []


# rejects an unknown video wall size
def test_hallucinated_video_wall_is_rejected(monkeypatch):
    calls = {"count": 0}

    def fake_complete(text):
        calls["count"] += 1
        return json.dumps({
            "client_name": "Sam",
            "video_wall": "20x10",
            "missing_fields": [],
        })

    monkeypatch.setattr(ai_intake, "_complete", fake_complete)
    with pytest.raises(ValueError):
        parse_inquiry("We want a huge video wall")
    assert calls["count"] == 2


# retries once after a bad reply
def test_invalid_json_retries_once(monkeypatch):
    calls = {"count": 0}

    def fake_complete(text):
        calls["count"] += 1
        if calls["count"] == 1:
            return "not json at all"
        return json.dumps({"client_name": "Alex", "missing_fields": ["headcount"]})

    monkeypatch.setattr(ai_intake, "_complete", fake_complete)
    parsed = parse_inquiry("Alex called about a party")

    assert calls["count"] == 2
    assert parsed.client_name == "Alex"
    assert parsed.headcount is None
    assert parsed.missing_fields == ["headcount"]


# reads the hosted model's message, not its reasoning
def test_groq_reply_uses_message_content(monkeypatch):
    monkeypatch.setattr(ai_intake, "GROQ_API_KEY", "test-key")

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps({
                "choices": [{
                    "message": {
                        "reasoning": "ignored",
                        "content": json.dumps({"client_name": "Priya", "missing_fields": []}),
                    }
                }]
            }).encode("utf-8")

    def fake_urlopen(request, timeout):
        assert request.full_url == ai_intake.GROQ_URL
        assert request.get_header("Authorization") == "Bearer test-key"
        assert timeout == ai_intake.LLM_TIMEOUT_SECONDS
        return FakeResponse()

    monkeypatch.setattr(ai_intake.urllib.request, "urlopen", fake_urlopen)
    parsed = parse_inquiry("Priya called about a wedding")
    assert parsed.client_name == "Priya"


# stops after one bad retry
def test_invalid_json_does_not_retry_past_once(monkeypatch):
    calls = {"count": 0}

    def fake_complete(text):
        calls["count"] += 1
        return "{still not json"

    monkeypatch.setattr(ai_intake, "_complete", fake_complete)
    with pytest.raises(ValueError):
        parse_inquiry("hello")
    assert calls["count"] == 2
