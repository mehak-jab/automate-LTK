"""Weekly plan review screen.

Run with:  uvicorn ltk_planner.app:app --reload
"""

from __future__ import annotations

import json
import os
from datetime import date, timedelta
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from . import db
from .calendar_events import upcoming_events
from .planner import PlannerError, generate_week_plan
from .trends import get_keywords

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")
DATA_DIR = Path(os.environ.get("LTK_DATA_DIR", ROOT / "data"))
DB_PATH = os.environ.get("LTK_DB_PATH", str(ROOT / "planner.db"))

app = FastAPI(title="LTK content planner")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
conn = db.connect(DB_PATH)


def monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def parse_week(week: str | None) -> date:
    try:
        return monday_of(date.fromisoformat(week)) if week else monday_of(date.today())
    except ValueError:
        return monday_of(date.today())


def load_profile() -> dict:
    path = DATA_DIR / "profile.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def week_context(week_start: date) -> tuple[list, list, dict]:
    profile = load_profile()
    events = upcoming_events(week_start, days=6, custom_events_path=DATA_DIR / "custom_events.csv")
    keywords = get_keywords(
        DATA_DIR / "keywords.csv",
        pinterest_token=os.environ.get("PINTEREST_ACCESS_TOKEN"),
        region=profile.get("region", "US"),
        interests=profile.get("pinterest_interests"),
    )
    return events, keywords, profile


@app.get("/", response_class=HTMLResponse)
def index(request: Request, week: str | None = None, error: str | None = None):
    week_start = parse_week(week)
    events, keywords, profile = week_context(week_start)
    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "week_start": week_start,
            "prev_week": week_start - timedelta(days=7),
            "next_week": week_start + timedelta(days=7),
            "events": events,
            "keywords": keywords,
            "profile": profile,
            "ideas": db.list_ideas(conn, week_start.isoformat()),
            "error": error,
        },
    )


@app.post("/generate")
def generate(week: str = Form(...), posts: int = Form(5)):
    week_start = parse_week(week)
    events, keywords, profile = week_context(week_start)
    try:
        plan = generate_week_plan(week_start, events, keywords, profile, posts=max(1, min(posts, 14)))
    except PlannerError as exc:
        return RedirectResponse(f"/?week={week_start}&error={exc}", status_code=303)
    db.save_ideas(conn, week_start.isoformat(), plan.ideas)
    return RedirectResponse(f"/?week={week_start}", status_code=303)


@app.post("/ideas/{idea_id}")
def update(
    idea_id: int,
    week: str = Form(...),
    status: str | None = Form(None),
    caption: str | None = Form(None),
    ltk_link: str | None = Form(None),
):
    db.update_idea(conn, idea_id, status=status, caption=caption, ltk_link=ltk_link)
    return RedirectResponse(f"/?week={parse_week(week)}#idea-{idea_id}", status_code=303)
