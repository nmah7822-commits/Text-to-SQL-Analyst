"""Creates the sample sales database (SQLite) used by the analyst.

The data is fictional and generated with a fixed random seed, so every run
produces the same tables. Amounts are in Pakistani rupees (Rs.).
"""
import os
import random
import sqlite3
from datetime import date, timedelta

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sales.db")

FIRST_NAMES = ["Ayesha", "Ali", "Fatima", "Hassan", "Zainab", "Usman", "Hira", "Bilal",
               "Sana", "Hamza", "Maryam", "Ahmed", "Noor", "Omar", "Iqra", "Saad",
               "Laiba", "Danish", "Amna", "Farhan"]
LAST_NAMES = ["Khan", "Malik", "Ahmed", "Sheikh", "Butt", "Chaudhry", "Raza",
              "Qureshi", "Siddiqui", "Iqbal"]
CITIES = [("Lahore", 22), ("Karachi", 24), ("Islamabad", 14), ("Rawalpindi", 8),
          ("Faisalabad", 10), ("Multan", 8), ("Peshawar", 7), ("Sialkot", 7)]
PRODUCTS = [
    ("Lawn Suit 3-Piece", "Clothing", 4500), ("Cotton Kurta", "Clothing", 2200),
    ("Denim Jacket", "Clothing", 5200), ("Winter Shawl", "Clothing", 3800),
    ("Wireless Earbuds", "Electronics", 6500), ("Smart Watch", "Electronics", 12500),
    ("Power Bank 10000mAh", "Electronics", 3200), ("Bluetooth Speaker", "Electronics", 5800),
    ("Bedsheet Set", "Home", 4200), ("Dinner Set", "Home", 8900),
    ("Table Lamp", "Home", 2600), ("Wall Clock", "Home", 1800),
    ("Face Serum", "Beauty", 2400), ("Perfume", "Beauty", 5500),
    ("Hair Dryer", "Beauty", 4600), ("Makeup Kit", "Beauty", 7200),
]
STATUSES = [("Delivered", 78), ("Pending", 10), ("Cancelled", 7), ("Returned", 5)]
PAYMENTS = [("Cash on Delivery", 50), ("Card", 22), ("JazzCash", 15), ("Easypaisa", 13)]


def _pick(rnd, weighted):
    values, weights = zip(*weighted)
    return rnd.choices(values, weights=weights, k=1)[0]


def create_database(path=DB_PATH, n_customers=200, n_orders=1500):
    """Create the database file if it does not exist yet."""
    if os.path.exists(path):
        return path

    rnd = random.Random(42)
    today = date.today()
    con = sqlite3.connect(path)
    cur = con.cursor()
    cur.executescript(
        """
        CREATE TABLE customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT,
            city TEXT,
            signup_date TEXT
        );
        CREATE TABLE products (
            product_id INTEGER PRIMARY KEY,
            name TEXT,
            category TEXT,
            price REAL
        );
        CREATE TABLE orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            product_id INTEGER,
            quantity INTEGER,
            total_amount REAL,
            order_date TEXT,
            status TEXT,
            payment_method TEXT
        );
        """
    )

    customers = []
    for cid in range(1, n_customers + 1):
        name = f"{rnd.choice(FIRST_NAMES)} {rnd.choice(LAST_NAMES)}"
        signup = today - timedelta(days=rnd.randint(30, 730))
        customers.append((cid, name, _pick(rnd, CITIES), signup.isoformat()))
    cur.executemany("INSERT INTO customers VALUES (?, ?, ?, ?)", customers)

    products = [(i, n, c, float(p)) for i, (n, c, p) in enumerate(PRODUCTS, start=1)]
    cur.executemany("INSERT INTO products VALUES (?, ?, ?, ?)", products)

    # Cheaper products sell more often.
    weights = [1 / p[3] for p in products]
    orders = []
    for oid in range(1, n_orders + 1):
        product = rnd.choices(products, weights=weights, k=1)[0]
        qty = rnd.choices([1, 2, 3], weights=[70, 22, 8], k=1)[0]
        days_ago = int(364 * (rnd.random() ** 1.3))
        orders.append((
            oid, rnd.randint(1, n_customers), product[0], qty,
            product[3] * qty, (today - timedelta(days=days_ago)).isoformat(),
            _pick(rnd, STATUSES), _pick(rnd, PAYMENTS),
        ))
    cur.executemany("INSERT INTO orders VALUES (?, ?, ?, ?, ?, ?, ?, ?)", orders)

    con.commit()
    con.close()
    return path


if __name__ == "__main__":
    print("Database ready:", create_database())