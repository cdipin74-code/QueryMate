"""Measures how often the answers match hand-written SQL.

    python evaluation/run_eval.py            # built-in engine
    python evaluation/run_eval.py --claude   # Claude engine (makes paid API calls)
"""
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from evaluation.questions import DEV, HELD_OUT
from querymate.database import ensure_database
from querymate.local_engine import LocalEngine, NotUnderstood
from querymate.safety import QueryFailed, UnsafeQuery, run_query


def same(a, b):
    clean = lambda rows: Counter(tuple(round(v, 2) if isinstance(v, float) else v for v in r) for r in rows)
    return clean(a) == clean(b)


def grade(engine, question, gold, db):
    """Returns one of: correct, refused correctly, refused, wrong."""
    try:
        rows = run_query(engine.answer(question).sql, db).rows
    except (NotUnderstood, UnsafeQuery, QueryFailed):
        return "refused correctly" if gold is None else "refused"
    if gold is None:
        return "wrong"
    return "correct" if same(rows, run_query(gold, db).rows) else "wrong"


def evaluate(engine, cases, db):
    return [(q, grade(engine, q, gold, db)) for q, gold in cases]


if __name__ == "__main__":
    db = ensure_database()
    if "--claude" in sys.argv:
        from querymate.llm_engine import ClaudeEngine
        engine = ClaudeEngine()
    else:
        engine = LocalEngine(db)
    for name, cases in (("Development", DEV), ("Held-out", HELD_OUT)):
        results = evaluate(engine, cases, db)
        counts = Counter(r for _, r in results)
        good = counts["correct"] + counts["refused correctly"]
        print(f"\n{name}: {good}/{len(cases)} right ({good / len(cases):.0%})  {dict(counts)}")
        for q, r in results:
            if r in ("wrong", "refused"):
                print(f"  {r:8} {q}")
