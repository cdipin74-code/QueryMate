"""Creates the sample store database and describes its schema."""
import random
import sqlite3
from datetime import date, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "store.db"

SCHEMA = """
CREATE TABLE customers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL,
    signup_date TEXT NOT NULL);
CREATE TABLE products (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE, category TEXT NOT NULL,
    price REAL NOT NULL);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY, customer_id INTEGER NOT NULL REFERENCES customers(id),
    order_date TEXT NOT NULL, status TEXT NOT NULL, payment_method TEXT NOT NULL);
CREATE TABLE order_items (
    id INTEGER PRIMARY KEY, order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL, unit_price REAL NOT NULL);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_items_order ON order_items(order_id);
"""

CITIES = {"Mumbai": 24, "Delhi": 21, "Bengaluru": 19, "Hyderabad": 13, "Chennai": 11, "Pune": 8, "Kolkata": 4}
STATUSES = {"Delivered": 82, "Cancelled": 9, "Returned": 5, "Pending": 4}
PAYMENTS = {"UPI": 52, "Card": 30, "Cash": 18}
PRODUCTS = {
    "Electronics": [("Wireless Earbuds", 1999), ("Smart Watch", 3499), ("Bluetooth Speaker", 1499),
                    ("Power Bank", 999), ("Laptop Stand", 1299)],
    "Books": [("Python Basics", 499), ("Data Structures Guide", 650), ("SQL Handbook", 550), ("Aptitude Workbook", 399)],
    "Clothing": [("Cotton T-Shirt", 599), ("Denim Jacket", 2199), ("Running Shoes", 2799), ("Hoodie", 1199)],
    "Home": [("Desk Lamp", 899), ("Coffee Mug", 299), ("Water Bottle", 449), ("Study Table", 4999)],
    "Sports": [("Yoga Mat", 799), ("Cricket Bat", 1899), ("Skipping Rope", 249), ("Badminton Racket", 1099)],
}
FIRST = "Aarav Diya Kabir Meera Rohan Ananya Vikram Isha Arjun Sneha Farhan Priya Joseph Kavya Imran Neha".split()
LAST = "Sharma Reddy Khan Iyer Patel Das Nair Singh Thomas Gupta Joshi Bose".split()


def _pick(rng, weights):
    return rng.choices(list(weights), list(weights.values()))[0]


def create_database(path=DB_PATH, seed=42):
    """Build the database from scratch. The same seed always gives the same data."""
    path = Path(path)
    path.unlink(missing_ok=True)
    rng = random.Random(seed)
    start, days = date(2024, 1, 1), 731  # 2024 and 2025
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)

    names = [f"{f} {l}" for f in FIRST for l in LAST]
    rng.shuffle(names)
    signups = []
    for i, name in enumerate(names, 1):
        signup = start + timedelta(days=rng.randrange(600))
        signups.append(signup)
        con.execute("INSERT INTO customers VALUES (?,?,?,?)", (i, name, _pick(rng, CITIES), signup.isoformat()))

    products = [(n, c, p) for c, items in PRODUCTS.items() for n, p in items]
    for i, row in enumerate(products, 1):
        con.execute("INSERT INTO products VALUES (?,?,?,?)", (i, *row))
    popularity = [rng.uniform(0.4, 2.0) for _ in products]

    item_id = 0
    for order_id in range(1, 3001):
        cid = rng.randrange(1, len(names) + 1)
        first_day = (signups[cid - 1] - start).days
        when = start + timedelta(days=rng.randrange(first_day, days))
        if when.month not in (10, 11) and rng.random() < 0.25:  # festive season gets more orders
            festive = date(when.year, 10, 1) + timedelta(days=rng.randrange(61))
            when = max(when, festive)
        con.execute("INSERT INTO orders VALUES (?,?,?,?,?)",
                    (order_id, cid, when.isoformat(), _pick(rng, STATUSES), _pick(rng, PAYMENTS)))
        chosen = {rng.choices(range(len(products)), popularity)[0] for _ in range(rng.choice([1, 1, 2, 3]))}
        for p in sorted(chosen):
            item_id += 1
            # Price at time of purchase: older orders may have had a discount.
            price = round(products[p][2] * rng.choice([1, 1, 0.9, 0.8]), 2)
            con.execute("INSERT INTO order_items VALUES (?,?,?,?,?)",
                        (item_id, order_id, p + 1, rng.choice([1, 1, 1, 2, 3]), price))
    con.commit()
    con.close()
    return path


def ensure_database(path=DB_PATH):
    return Path(path) if Path(path).exists() else create_database(path)


if __name__ == "__main__":
    print("Created", create_database())
