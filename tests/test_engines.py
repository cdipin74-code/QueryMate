import json
from types import SimpleNamespace as NS

import pytest

from evaluation.questions import DEV, HELD_OUT
from evaluation.run_eval import evaluate
from querymate.database import create_database
from querymate.llm_engine import ClaudeEngine
from querymate.local_engine import LocalEngine, NotUnderstood
from querymate.safety import UnsafeQuery, run_query


@pytest.fixture(scope="module")
def engine(db):
    return LocalEngine(db)


def test_development_questions_all_pass(engine, db):
    assert [q for q, r in evaluate(engine, DEV, db) if r not in ("correct", "refused correctly")] == []


def test_held_out_questions_are_never_answered_wrongly(engine, db):
    assert [q for q, r in evaluate(engine, HELD_OUT, db) if r == "wrong"] == []


@pytest.mark.parametrize("q", ["", "???", "revenue forecast", "top 0 products", "revenue of Bob'; DROP TABLE orders",
                               "how many products in Delhi", "highest revenue", "average price in 2024"])
def test_unclear_questions_are_refused(engine, q):
    with pytest.raises(NotUnderstood):
        engine.answer(q)


def test_revenue_by_category_adds_up_to_total(engine, db):
    total = run_query(engine.answer("total revenue").sql, db).rows[0][0]
    parts = run_query(engine.answer("revenue by category").sql, db).rows
    assert sum(r[1] for r in parts) == pytest.approx(total, abs=0.05)


def test_same_seed_gives_same_data(db, tmp_path):
    other = create_database(tmp_path / "again.db")
    q = "SELECT SUM(quantity * unit_price), COUNT(*) FROM order_items"
    assert run_query(q, db).rows == run_query(q, other).rows


def fake_claude(stop="end_turn", **data):
    reply = NS(stop_reason=stop, content=[NS(type="text", text=json.dumps(data))])
    return ClaudeEngine(NS(beta=NS(messages=NS(create=lambda **kw: reply))))


def test_claude_reply_becomes_an_answer(db):
    a = fake_claude(can_answer=True, sql="SELECT COUNT(*) FROM orders", explanation="Counts orders.").answer("q")
    assert run_query(a.sql, db).rows == [(3000,)]


def test_claude_refusals_and_unsafe_sql_are_handled(db):
    with pytest.raises(NotUnderstood):
        fake_claude(can_answer=False, sql="", explanation="No such data.").answer("q")
    with pytest.raises(NotUnderstood):
        fake_claude(stop="refusal").answer("q")
    bad = fake_claude(can_answer=True, sql="DROP TABLE orders", explanation="").answer("q")
    with pytest.raises(UnsafeQuery):
        run_query(bad.sql, db)
