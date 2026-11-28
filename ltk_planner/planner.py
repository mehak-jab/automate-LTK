"""AI post idea generator.

Takes the week's shopping events, trend keywords and your creator profile and
asks Claude for a week of post ideas. Each idea includes a caption and the
product search terms to use in the LTK app, since LTK posts and links are made
by you in the LTK app (LTK has no public posting API).
"""

from __future__ import annotations

import json
from datetime import date
from enum import Enum

import anthropic
from pydantic import BaseModel, ConfigDict, Field

from .calendar_events import Event
from .trends import Keyword

MODEL = "claude-opus-5-5"


class PostFormat(str, Enum):
    ltk_post = "ltk_post"
    reel = "reel"
    story = "story"
    carousel = "carousel"
    pin = "pin"


class PostIdea(BaseModel):
    model_config = ConfigDict(extra="forbid")

    post_date: str = Field(description="YYYY-MM-DD, within the planned week")
    title: str = Field(description="Short internal name for the idea")
    event: str = Field(description="Calendar event or trend this idea ties to")
    format: PostFormat
    hook: str = Field(description="First line or on-screen text that stops the scroll")
    caption: str = Field(description="Ready-to-post caption ending with a call to action to shop on LTK")
    hashtags: list[str]
    product_searches: list[str] = Field(
        description="Search terms to find products for this post in the LTK app"
    )
    why: str = Field(description="One sentence on why this should perform now")


class WeekPlan(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ideas: list[PostIdea]


class PlannerError(RuntimeError):
    pass


SYSTEM_PROMPT = """You plan shoppable content for an LTK (shopltk.com) creator.
Suggest posts that tie the creator's niche to what shoppers are looking for this
week: upcoming shopping dates, seasons and trending searches. Favor ideas that
convert, such as gift guides, outfit or room formulas, deal roundups and
"what I bought" posts. Write captions in the creator's voice, keep them short,
and end each with a clear call to shop the products on LTK. Spread posts
across the week and across the creator's platforms. Do not invent prices,
discounts or specific brand claims."""


def build_prompt(
    week_start: date,
    events: list[Event],
    keywords: list[Keyword],
    profile: dict,
    posts: int,
) -> str:
    event_lines = [
        f"- {e.name} on {e.date.isoformat()} ({e.category}; start posting {e.window_start.isoformat()}). {e.hint}"
        for e in events
    ] or ["- No major shopping dates this week. Lean on trends and evergreen content."]
    keyword_lines = [
        f"- {k.keyword}" + (f" (+{k.growth_wow:.0f}% this week)" if k.growth_wow else "")
        + (f" - {k.note}" if k.note else "")
        for k in keywords[:30]
    ] or ["- No keyword data."]
    return (
        f"Plan {posts} posts for the week starting {week_start.isoformat()}.\n\n"
        f"Creator profile:\n{json.dumps(profile, indent=2)}\n\n"
        "Shopping calendar for this week:\n" + "\n".join(event_lines) + "\n\n"
        "Trending and saved keywords:\n" + "\n".join(keyword_lines)
    )


def generate_week_plan(
    week_start: date,
    events: list[Event],
    keywords: list[Keyword],
    profile: dict,
    posts: int = 5,
    client: anthropic.Anthropic | None = None,
) -> WeekPlan:
    client = client or anthropic.Anthropic()
    response = client.beta.messages.create(
        model=MODEL,
        max_tokens=16000,
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
        output_config={
            "effort": "medium",
            "format": {"type": "json_schema", "schema": WeekPlan.model_json_schema()},
        },
        system=SYSTEM_PROMPT,
        messages=[
            {"role": "user", "content": build_prompt(week_start, events, keywords, profile, posts)}
        ],
    )
    if response.stop_reason == "refusal":
        raise PlannerError("Claude declined to plan this week. Try changing the profile or keywords.")
    if response.stop_reason == "max_tokens":
        raise PlannerError("The plan was cut off. Try asking for fewer posts.")
    text = "".join(b.text for b in response.content if b.type == "text")
    try:
        return WeekPlan.model_validate_json(text)
    except ValueError as exc:
        raise PlannerError(f"Could not read the plan Claude returned: {exc}") from exc
