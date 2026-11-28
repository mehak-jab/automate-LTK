# automate-LTK

A content planner for LTK creators. Each week it looks at the shopping calendar and trending keywords and uses Claude to suggest post ideas, each with a hook, a caption, hashtags and the product searches to run in the LTK app. You approve, edit or skip each idea, then paste in the LTK link after you post.

This is **week 1** of the plan: planning and review only. Auto-posting to Pinterest and Instagram comes next.

> LTK has no public API for creating posts or affiliate links, so you still make the LTK post and links yourself in the LTK app. The planner gives you everything you need for that.

## Setup

You need Python 3.10 or newer.

```bash
git clone https://github.com/mehak-jab/automate-LTK.git
cd automate-LTK
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then add your ANTHROPIC_API_KEY
uvicorn ltk_planner.app:app --reload
```

Then open http://127.0.0.1:8000.

## Make it yours

Everything you'll want to change is in `data/`:

| File | What it is |
| --- | --- |
| `profile.json` | Your niche, style, audience, voice, platforms and posts per week. Claude writes in this voice. |
| `keywords.csv` | Keywords you want to rank for or that are trending for you. |
| `custom_events.csv` | Sales whose dates change every year (Prime Day, LTK sales, Nordstrom Anniversary). Update these when the dates are announced. |

Holidays, seasons, Black Friday, Cyber Monday and gifting dates are calculated automatically for every year (`ltk_planner/calendar_events.py`). Each one has a "lead time" so ideas start showing up before the date, such as 3 weeks before Mother's Day.

### Pinterest trends (optional)

Set `PINTEREST_ACCESS_TOKEN` in `.env` to add Pinterest's top trending keywords. This needs a Pinterest developer app with access to the [Trends API](https://developers.pinterest.com/docs/analytics-and-reports/trends/). Without it, the planner uses only `keywords.csv`.

## How it works

```
calendar_events.py  ->  upcoming shopping dates for the week
trends.py           ->  your keywords + Pinterest trends
planner.py          ->  Claude (claude-opus-5-5) turns both into post ideas (structured JSON)
db.py               ->  saves ideas in planner.db (SQLite)
app.py + templates/ ->  the weekly review screen
```

## Tests

```bash
pytest
```

## Roadmap

1. **Week 1 (this):** calendar, keywords, AI ideas and the review screen.
2. **Week 2:** connect Pinterest and Instagram, schedule approved ideas with your LTK link.
3. **Later:** TikTok (after TikTok's app review), and learning from post performance.
