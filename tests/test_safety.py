import pytest

from querymate.safety import QueryFailed, UnsafeQuery, run_query


@pytest.mark.parametrize("sql", [
    "DROP TABLE customers", "DELETE FROM orders", "UPDATE products SET price = 0",
    "INSERT INTO products VALUES (99,'x','y',1)", "SELECT 1; DROP TABLE orders",
    "PRAGMA table_info(customers)", "ATTACH DATABASE 'other.db' AS other",
    "SELECT * FROM sqlite_master", "SELECT load_extension('x')", "SELECT hex(zeroblob(999999999))",
    "WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM t) SELECT * FROM t",
    "CREATE TABLE x (a)", "",
])
def test_unsafe_sql_is_blocked_and_changes_nothing(db, sql):
    before = db.read_bytes()
    with pytest.raises(UnsafeQuery):
        run_query(sql, db)
    assert db.read_bytes() == before


def test_words_like_drop_inside_text_are_fine(db):
    assert run_query("SELECT COUNT(*) FROM products WHERE name = 'DROP TABLE'", db).rows == [(0,)]


def test_subqueries_ctes_and_windows_work(db):
    sql = """WITH t AS (SELECT category, COUNT(*) n FROM products GROUP BY 1)
             SELECT category, RANK() OVER (ORDER BY n DESC) FROM t"""
    assert len(run_query(sql, db).rows) == 5


def test_slow_query_is_stopped(db):
    with pytest.raises(QueryFailed, match="longer"):
        run_query("SELECT COUNT(*) FROM order_items a, order_items b, order_items c", db, timeout_s=0.2)


def test_rows_are_limited(db):
    r = run_query("SELECT * FROM orders", db, max_rows=10)
    assert len(r.rows) == 10 and r.truncated


def test_bad_sql_gives_clear_error(db):
    with pytest.raises(QueryFailed):
        run_query("SELECT nope FROM orders", db)
