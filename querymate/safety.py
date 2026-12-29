"""Runs untrusted SQL safely.

Checking SQL text for words like DROP is easy to bypass and blocks valid queries,
so SQLite itself enforces the rules here:
  1. the file is opened read-only
  2. an authorizer callback allows only SELECTs on known tables and known functions
  3. a time limit stops slow queries
  4. a row limit keeps results small
"""
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

ALLOWED_TABLES = {"customers", "products", "orders", "order_items"}
ALLOWED_FUNCTIONS = {
    "count", "sum", "avg", "min", "max", "total", "round", "abs", "coalesce", "ifnull", "nullif", "iif",
    "strftime", "date", "julianday", "lower", "upper", "length", "substr", "trim", "like", "cast",
    "row_number", "rank", "dense_rank", "lag", "lead",
}


class UnsafeQuery(Exception):
    """The query tried something that is not allowed."""


class QueryFailed(Exception):
    """The query was allowed but could not run."""


@dataclass
class Result:
    columns: list
    rows: list
    truncated: bool
    ms: float


def _authorize(action, arg1, arg2, _db, _source):
    if action == sqlite3.SQLITE_SELECT:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ and (arg1 or "").lower() in ALLOWED_TABLES:
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION and (arg2 or "").lower() in ALLOWED_FUNCTIONS:
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def run_query(sql, db_path, max_rows=500, timeout_s=2.0):
    con = sqlite3.connect(Path(db_path).resolve().as_uri() + "?mode=ro", uri=True)
    try:
        con.set_authorizer(_authorize)
        started = time.perf_counter()
        con.set_progress_handler(lambda: time.perf_counter() - started > timeout_s, 1000)
        try:
            cur = con.execute(sql)
            rows = cur.fetchmany(max_rows + 1)
        except (sqlite3.Error, sqlite3.Warning) as e:
            text = str(e)
            if "not authorized" in text or "prohibited" in text:
                raise UnsafeQuery("Blocked: only read-only queries on the store tables are allowed.") from e
            if "one statement" in text:
                raise UnsafeQuery("Blocked: only one statement can run at a time.") from e
            if "interrupted" in text:
                raise QueryFailed(f"Stopped: the query took longer than {timeout_s:g} seconds.") from e
            raise QueryFailed(f"SQL error: {text}") from e
        if cur.description is None:
            raise UnsafeQuery("Blocked: that is not a query.")
        ms = (time.perf_counter() - started) * 1000
        return Result([d[0] for d in cur.description], rows[:max_rows], len(rows) > max_rows, ms)
    finally:
        con.close()
