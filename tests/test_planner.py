from datetime import date
from types import SimpleNamespace

import httpx
import pytest

from ltk_planner import db
from ltk_planner.calendar_events import built_in_events, load_custom_events, nth_weekday, upcoming_events
from ltk_planner.planner import PlannerError, PostIdea, WeekPlan, build_prompt, generate_week_plan
from ltk_planner.trends import fetch_pinterest_trends, get_keywords

SAMPLE_IDEA = {
    "post_date": "2026-11-23",
    "title": "Black Friday wishlist",
    "event": "Black Friday",
    "format": "carousel",
    "hook": "Everything I'm grabbing this Black Friday",
    "caption": "My wishlist is live. Shop it on LTK!",
    "hashtags": ["#blackfriday", "#ltkholiday"],
    "product_searches": ["cashmere sweater", "robot vacuum"],
    "why": "Shoppers are building Black Friday lists this week.",
}


# --- calendar ---------------------------------------------------------------

def test_rule_based_dates():
    assert nth_weekday(2026, 11, 3, 4) == date(2026, 11, 26)  # Thanksgiving
    assert nth_weekday(2027, 5, 6, 2) == date(2027, 5, 9)  # Mother's Day
    assert nth_weekday(2026, 5, 0, -1) == date(2026, 5, 25)  # Memorial Day
    events = {e.name: e.date for e in built_in_events(2026)}
    assert events["Black Friday"] == date(2026, 11, 27)
    assert events["Cyber Monday"] == date(2026, 11, 30)
    assert events["Easter"] == date(2026, 4, 5)


def test_upcoming_includes_events_in_their_lead_window():
    names = [e.name for e in upcoming_events(date(2026, 11, 23), days=6)]
    assert "Black Friday" in names
    assert "Christmas" in names  # 30 day lead window starts Nov 25
    assert "Halloween" not in names


def test_upcoming_crosses_year_boundary():
    names = [e.name for e in upcoming_events(date(2026, 12, 28), days=6)]
    assert "New Year reset" in names


def test_custom_events_skip_comment_rows(tmp_path):
    path = tmp_path / "events.csv"
    path.write_text(
        "name,date,lead_days,category,hint\n# a comment,,,,\nPrime Day,2027-07-13,10,sale,deals\n"
    )
    events = load_custom_events(path)
    assert [e.name for e in events] == ["Prime Day"]
    assert events[0].lead_days == 10


# --- trends -----------------------------------------------------------------

def test_pinterest_trends_parses_response():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer tok"
        assert "/trends/keywords/US/top/growing" in request.url.path
        return httpx.Response(200, json={"trends": [{"keyword": "Plaid Pajamas", "pct_growth_wow": 120}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    result = fetch_pinterest_trends("tok", client=client)
    assert result[0].keyword == "Plaid Pajamas"
    assert result[0].growth_wow == 120


def test_pinterest_trends_returns_empty_on_error():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401)))
    assert fetch_pinterest_trends("bad", client=client) == []


def test_keywords_dedupe(tmp_path):
    path = tmp_path / "k.csv"
    path.write_text("keyword,note\nGift guide,\ngift guide,dupe\n")
    assert [k.keyword for k in get_keywords(path)] == ["Gift guide"]


# --- planner ----------------------------------------------------------------

class FakeMessages:
    def __init__(self, text, stop_reason="end_turn"):
        self.text, self.stop_reason, self.kwargs = text, stop_reason, None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            stop_reason=self.stop_reason,
            content=[SimpleNamespace(type="text", text=self.text)],
        )


def fake_client(text, stop_reason="end_turn"):
    messages = FakeMessages(text, stop_reason)
    return SimpleNamespace(beta=SimpleNamespace(messages=messages)), messages


def test_generate_week_plan_parses_ideas():
    client, messages = fake_client(WeekPlan(ideas=[PostIdea(**SAMPLE_IDEA)]).model_dump_json())
    events = upcoming_events(date(2026, 11, 23), days=6)
    plan = generate_week_plan(date(2026, 11, 23), events, [], {"niche": "fashion"}, client=client)
    assert plan.ideas[0].title == "Black Friday wishlist"
    assert messages.kwargs["model"] == "claude-opus-5-5"
    assert messages.kwargs["output_config"]["format"]["type"] == "json_schema"
    assert "Black Friday" in messages.kwargs["messages"][0]["content"]


def test_generate_week_plan_raises_on_refusal():
    client, _ = fake_client("", stop_reason="refusal")
    with pytest.raises(PlannerError):
        generate_week_plan(date(2026, 11, 23), [], [], {}, client=client)


def test_prompt_handles_empty_inputs():
    prompt = build_prompt(date(2026, 6, 1), [], [], {}, 3)
    assert "No major shopping dates" in prompt
    assert "Plan 3 posts" in prompt


# --- storage ----------------------------------------------------------------

def test_db_roundtrip(tmp_path):
    conn = db.connect(tmp_path / "t.db")
    db.save_ideas(conn, "2026-11-23", [PostIdea(**SAMPLE_IDEA)])
    [idea] = db.list_ideas(conn, "2026-11-23")
    assert idea["hashtags"] == ["#blackfriday", "#ltkholiday"]
    db.update_idea(conn, idea["id"], status="approved", ltk_link=" https://liketk.it/abc ")
    [idea] = db.list_ideas(conn, "2026-11-23")
    assert idea["status"] == "approved"
    assert idea["ltk_link"] == "https://liketk.it/abc"
    with pytest.raises(ValueError):
        db.update_idea(conn, idea["id"], status="posted")
