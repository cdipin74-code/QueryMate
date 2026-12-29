"""Turns a question into SQL with rules. No internet, API key or cost.

Steps: find known values (cities, products...), dates, metrics, groupings and
rankings, removing each phrase once it is understood. If any meaningful word is
left over, refuse. A clear "I don't understand" is better than a wrong number.
"""
import re
import sqlite3
from dataclasses import dataclass, field


class NotUnderstood(Exception):
    pass


@dataclass
class Answer:
    sql: str
    explanation: str


MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august",
          "september", "october", "november", "december"]
SALE = "oi.quantity * oi.unit_price"
METRICS = {  # name: (SQL, column alias, needs order_items, description)
    "revenue": (f"ROUND(SUM({SALE}), 2)", "revenue", True, "total revenue"),
    "units": ("SUM(oi.quantity)", "units_sold", True, "units sold"),
    "aov": (f"ROUND(SUM({SALE}) / COUNT(DISTINCT o.id), 2)", "avg_order_value", True, "average order value"),
    "orders": ("COUNT(DISTINCT o.id)", "orders", False, "number of orders"),
    "customers": ("COUNT(DISTINCT c.id)", "customers", False, "number of customers"),
    "products": ("COUNT(*)", "products", False, "number of products"),
    "avg_price": ("ROUND(AVG(p.price), 2)", "avg_price", False, "average list price"),
    "price": ("p.price", "price", False, "list price"),
}
# Order matters: specific phrases come before general ones.
METRIC_PATTERNS = [
    ("aov", r"(average|avg|mean) (order (value|size)|basket value)|\baov\b"),
    ("avg_price", r"(average|avg|mean) (product )?prices?"),
    ("units", r"(how many|number of) (units|items|products|pieces)( were| was| are| got)? (sold|bought)"
              r"|(units|items|quantity)( sold)?\b"),
    ("customers", r"(how many|number of|count of|total) (unique |new )?customers|customer count"),
    ("products", r"(how many|number of|count of|total) products|product count"),
    ("orders", r"(how many|number of|count of|total) (?=(\w+ )?orders)|order count"),
    ("revenue", r"\b(revenue|sales|earnings|turnover|income|spend|spent|spending|spenders?|money|earned|earn)\b"),
    ("units", r"\b(sold|selling|sell|sells|popular|bought)\b"),
]
DIMENSIONS = {  # name: (pattern, select, group by, alias)
    "category": (r"(product )?categor(y|ies)", "p.category", "p.category", "category"),
    "payment": (r"payment (methods?|modes?|types?)", "o.payment_method", "o.payment_method", "payment_method"),
    "status": (r"(order )?status(es)?", "o.status", "o.status", "status"),
    "city": (r"cit(y|ies)", "c.city", "c.city", "city"),
    "month": (r"months?|monthly", "strftime('%Y-%m', {date})", "1", "month"),
    "year": (r"years?|yearly", "strftime('%Y', {date})", "1", "year"),
    "customer": (r"customers?|buyers?", "c.name", "c.id", "customer"),
    "product": (r"products?|items?", "p.name", "p.id", "product"),
}
GROUP_WORDS = {"by", "per", "each", "every", "which", "what", "top", "bottom", "best", "worst", "monthly", "yearly"}
HIGH = r"\b(top|highest|most|best|largest|biggest|maximum|max)\b"
LOW = r"\b(bottom|lowest|least|worst|smallest|fewest|minimum|min)\b"
FILLER = set("""a an the of in on for from to and or by per each every all is are was were be been do does did have has
had with show me give tell list display find get what whats which who how much many our we us i my please can you
total overall number count store shop there their trend over time breakdown split compare comparison between
across wise placed place made make using via paid pay through when during generated generate value that it s""".split())


def _literal(value):
    return "'" + value.replace("'", "''") + "'"


@dataclass
class _Parse:
    text: str
    where: list = field(default_factory=list)
    notes: list = field(default_factory=list)

    def take(self, pattern):
        """Match a pattern and remove it from the remaining text."""
        m = re.search(pattern, self.text)
        if m:
            self.text = self.text[:m.start()] + " " + self.text[m.end():]
            self.text = re.sub(r"\s+", " ", self.text)
        return m


class LocalEngine:
    name = "Built-in engine"

    def __init__(self, db_path):
        con = sqlite3.connect(db_path)
        try:
            read = lambda q: [r[0] for r in con.execute(q)]
            self.values = {
                "p.name": read("SELECT name FROM products ORDER BY LENGTH(name) DESC"),
                "p.category": read("SELECT DISTINCT category FROM products"),
                "c.city": read("SELECT DISTINCT city FROM customers"),
                "o.status": read("SELECT DISTINCT status FROM orders"),
                "o.payment_method": read("SELECT DISTINCT payment_method FROM orders"),
            }
            self.latest_year = int(read("SELECT MAX(strftime('%Y', order_date)) FROM orders")[0])
        finally:
            con.close()

    def answer(self, question):
        text = re.sub(r"[^a-z0-9\- ]", " ", question.lower().replace("'s", ""))
        p = _Parse(" " + re.sub(r"\s+", " ", text).strip() + " ")
        if not p.text.strip():
            raise NotUnderstood("Please type a question.")

        self._values(p)
        signup = bool(p.take(r"\b(sign(ed)? ?ups?|joined|join|registered|new(?= customers))\b"))
        date_col = "c.signup_date" if signup else "o.order_date"
        self._dates(p, date_col)
        pricey = p.take(r"\b(most expensive|costliest|priciest|highest priced?)\b")
        cheap = None if pricey else p.take(r"\b(cheapest|least expensive|lowest priced?)\b")
        limit = p.take(r"\b(?:top|bottom|best|worst)? ?(\d{1,3})\b(?! ?(?:days|months))")
        # Keep the ranking word that the limit pattern may have removed.
        rank_text = (limit.group(0) if limit else "") + " " + p.text

        metric = next((name for name, pat in METRIC_PATTERNS if p.take(pat)), None)
        dims, single = self._dimensions(p, metric, rank_text, bool(limit or pricey or cheap))
        if metric is None and re.search(r"\borders?\b", p.text):
            metric = "orders"
        p.text = re.sub(r"\borders?\b", " ", p.text)

        low = bool(re.search(LOW, rank_text)) or bool(cheap)
        ranked = low or bool(re.search(HIGH, rank_text)) or bool(limit) or bool(pricey)
        p.text = re.sub(LOW, " ", re.sub(HIGH, " ", p.text))

        if pricey or cheap:
            if metric or dims != ["product"]:
                raise NotUnderstood("I can rank products by price, but not combine that with another measure.")
            metric = "price"
        if signup and metric is None:
            metric = "customers"
        if metric is None and ranked and dims:
            metric = "revenue"

        left = [w for w in p.text.split() if w not in FILLER]
        if left:
            raise NotUnderstood("I don't know what to do with: " + ", ".join(left))
        if metric is None:
            raise NotUnderstood("I couldn't tell what to measure. Try revenue, orders, units sold or customers.")
        if ranked and not dims:
            raise NotUnderstood("I couldn't tell what to rank. Try 'top 5 products by revenue'.")
        if signup and metric != "customers":
            raise NotUnderstood("Sign-up dates only work with counts of customers.")
        n = None
        if ranked:
            n = int(limit.group(1)) if limit else (1 if single else 5)
            if n < 1:
                raise NotUnderstood("The number of results must be at least 1.")
        return self._build(p, metric, dims, date_col, n, low)

    def _values(self, p):
        for column, values in self.values.items():
            found = []
            for v in values:
                plural = "" if column != "p.name" else "s?"
                if p.take(rf"\b{re.escape(v.lower())}{plural}\b"):
                    found.append(v)
            if found:
                test = f"= {_literal(found[0])}" if len(found) == 1 else f"IN ({', '.join(map(_literal, found))})"
                p.where.append((column[0], f"{column} {test}"))
                p.notes.append("only " + " or ".join(found))

    def _dates(self, p, col):
        def add(sql, note):
            p.where.append(("date", sql))
            p.notes.append(note)

        m = p.take(r"\b(?:last|past) (\d{1,3}) (day|month)s?\b")
        if m:
            n, unit = int(m.group(1)), m.group(2)
            add(f"{col} > date((SELECT MAX(order_date) FROM orders), '-{n} {unit}s')",
                f"last {n} {unit}s of available data")
        m = p.take(r"\bq([1-4])\b")
        if m:
            q = int(m.group(1))
            add(f"CAST(strftime('%m', {col}) AS INTEGER) BETWEEN {q * 3 - 2} AND {q * 3}", f"quarter {q}")
        months = [i for i, name in enumerate(MONTHS, 1) if p.take(rf"\b({name}|{name[:3]})\b")]
        if months:
            add(f"strftime('%m', {col}) IN ({', '.join(repr(f'{i:02d}') for i in months)})",
                "in " + " or ".join(MONTHS[i - 1].title() for i in months))
        years = []
        while m := p.take(r"\b(20\d\d)\b"):
            years.append(int(m.group(1)))
        if p.take(r"\b(this|current) year\b"):
            years.append(self.latest_year)
        if p.take(r"\b(last|previous) year\b"):
            years.append(self.latest_year - 1)
        if years:
            add(f"strftime('%Y', {col}) IN ({', '.join(repr(str(y)) for y in years)})",
                "in " + " or ".join(map(str, years)))

    def _dimensions(self, p, metric, rank_text, forced):
        dims, single = [], False
        for name, (pattern, *_rest) in DIMENSIONS.items():
            m = re.search(rf"\b({pattern})\b", p.text)
            if not m:
                continue
            before = p.text[:m.start()].split()[-3:]
            after = p.text[m.end():].split()[:1]
            ranking = re.search(HIGH + "|" + LOW, " ".join(before))
            grouped = (GROUP_WORDS & set(before) or ranking or forced or metric is None
                       or after in (["by"], ["wise"]) or m.group(1) in ("monthly", "yearly"))
            if not grouped and name not in ("customer", "product"):
                continue  # leaves the word behind, so the question is refused
            p.take(rf"\b({pattern})\b")
            if grouped:
                dims.append(name)
                single = single or not re.search(r"(s|ly)$", m.group(1)) or m.group(1) == "status"
        if len(dims) > 2:
            raise NotUnderstood("I can group by at most two things at a time.")
        return dims, single

    def _build(self, p, metric, dims, date_col, n, low):
        expr, alias, needs_items, label = METRICS[metric]
        used = {t for t, _ in p.where}
        where = [sql for _, sql in p.where]
        by_product = bool({"category", "product"} & set(dims)) or "p" in used
        by_customer = bool({"city", "customer"} & set(dims)) or "c" in used
        signup = date_col.startswith("c.")
        by_order = bool({"payment", "status"} & set(dims)) or "o" in used
        has_date = "date" in used or bool({"month", "year"} & set(dims))

        if metric in ("products", "avg_price", "price"):
            if by_customer or by_order or has_date:
                raise NotUnderstood("Product prices and counts can only be filtered by category or product.")
            source = "products p"
        elif metric == "customers" and not (by_product or by_order or (has_date and not signup)):
            source = "customers c"
        else:
            source = "orders o"
            if metric == "customers" or by_customer or signup:
                source += "\nJOIN customers c ON c.id = o.customer_id"
            if needs_items or by_product:
                source += "\nJOIN order_items oi ON oi.order_id = o.id"
            if by_product:
                source += "\nJOIN products p ON p.id = oi.product_id"
        if needs_items and "o" not in {c[0] for c in where if "status" in c} and "status" not in dims:
            where.append("o.status <> 'Cancelled'")
            p.notes.append("cancelled orders excluded")

        cols, groups = [], []
        for i, d in enumerate(dims, 1):
            _, select, group, name = DIMENSIONS[d]
            cols.append(f"{select.format(date=date_col)} AS {name}")
            groups.append(str(i) if group == "1" else group)
        sql = f"SELECT {', '.join(cols + [f'{expr} AS {alias}'])}\nFROM {source}"
        if where:
            sql += "\nWHERE " + "\n  AND ".join(where)
        if groups and metric != "price":
            sql += "\nGROUP BY " + ", ".join(groups)
        if n is not None:
            sql += f"\nORDER BY {alias} {'ASC' if low else 'DESC'}\nLIMIT {n}"
        elif dims:
            timed = [d for d in dims if d in ("month", "year")]
            sql += f"\nORDER BY {timed[0]}" if timed else f"\nORDER BY {alias} DESC"

        text = label[0].upper() + label[1:]
        if dims:
            text += " by " + " and ".join(d.replace("payment", "payment method") for d in dims)
        if n is not None:
            text += f", {'lowest' if low else 'highest'} {n}"
        return Answer(sql, text + (" (" + "; ".join(p.notes) + ")" if p.notes else "") + ".")
