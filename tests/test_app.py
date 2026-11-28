import importlib

from fastapi.testclient import TestClient

from ltk_planner.planner import PostIdea, WeekPlan
from tests.test_planner import SAMPLE_IDEA


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("LTK_DB_PATH", str(tmp_path / "app.db"))
    monkeypatch.delenv("PINTEREST_ACCESS_TOKEN", raising=False)
    import ltk_planner.app as app_module

    app_module = importlib.reload(app_module)
    monkeypatch.setattr(
        app_module,
        "generate_week_plan",
        lambda *a, **k: WeekPlan(ideas=[PostIdea(**SAMPLE_IDEA)]),
    )
    return TestClient(app_module.app)


def test_generate_review_and_approve(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)

    page = client.get("/?week=2026-11-25")
    assert page.status_code == 200
    assert "Week of November 23, 2026" in page.text
    assert "Black Friday" in page.text  # from the calendar

    client.post("/generate", data={"week": "2026-11-23", "posts": 3})
    page = client.get("/?week=2026-11-23")
    assert "Black Friday wishlist" in page.text
    assert "robot vacuum" in page.text

    client.post(
        "/ideas/1",
        data={"week": "2026-11-23", "status": "approved", "caption": "Edited!", "ltk_link": "https://liketk.it/x"},
    )
    page = client.get("/?week=2026-11-23")
    assert "status-approved" in page.text
    assert "Edited!" in page.text
    assert "https://liketk.it/x" in page.text
