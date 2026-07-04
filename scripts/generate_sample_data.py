"""Generate demo datasets for the ingestion walkthrough.

Produces (in data/samples/):
  sales_2026_q1.csv     — Q1 order lines, with intentional duplicates and
                          invalid rows (to demo cleaning); star-schema contract
  sales_2026_april.json — April order lines as a JSON array (clean)
  customers.csv         — customer master with a few missing emails
  products.csv          — product master
  orders.csv            — order headers (region, payment method, status)
  payments.csv          — payment transactions incl. failed/refunded
  web_events.csv        — 30 days of clickstream with weekly seasonality

Run:  python scripts/generate_sample_data.py
"""
import csv
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

random.seed(42)

OUT_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"

PRODUCTS = [
    ("P-1001", "Aurora Standing Desk", "Furniture", 549.00),
    ("P-1002", "Nimbus Ergonomic Chair", "Furniture", 329.00),
    ("P-1003", "Flux 27\" Monitor", "Electronics", 289.99),
    ("P-1004", "Torrent Mechanical Keyboard", "Electronics", 129.50),
    ("P-1005", "Drift Wireless Mouse", "Electronics", 59.99),
    ("P-1006", "Summit Laptop Stand", "Accessories", 79.00),
    ("P-1007", "Haven Desk Lamp", "Accessories", 45.25),
    ("P-1008", "Pulse USB-C Dock", "Electronics", 199.00),
    ("P-1009", "Cove Acoustic Panel", "Office Supplies", 89.00),
    ("P-1010", "Ridge Notebook Set", "Office Supplies", 24.99),
]

CUSTOMERS = [
    ("C-2001", "Acme Robotics", "ops@acmerobotics.com", "United States", "Enterprise"),
    ("C-2002", "Borealis Labs", "purchasing@borealislabs.io", "Canada", "Startup"),
    ("C-2003", "Cinder Analytics", "finance@cinder.ai", "United Kingdom", "SMB"),
    ("C-2004", "Deltawave GmbH", "einkauf@deltawave.de", "Germany", "Enterprise"),
    ("C-2005", "Ember Studio", "hello@emberstudio.co", "Australia", "Startup"),
    ("C-2006", "Fjord Systems", "it@fjordsystems.no", "Norway", "SMB"),
    ("C-2007", "Glacier Health", "procurement@glacierhealth.com", "United States", "Enterprise"),
    ("C-2008", "Harbor Fintech", "admin@harborfin.tech", "Singapore", "Startup"),
]

HEADER = [
    "order_id", "order_date", "product_id", "product_name", "category",
    "customer_id", "customer_name", "email", "country", "segment",
    "quantity", "unit_price",
]


def make_rows(start: date, end: date, first_order: int, count: int) -> list[list]:
    rows = []
    days = (end - start).days
    for i in range(count):
        product = random.choice(PRODUCTS)
        customer = random.choice(CUSTOMERS)
        order_date = start + timedelta(days=random.randint(0, days))
        rows.append([
            f"SO-{first_order + i:05d}",
            order_date.isoformat(),
            product[0], product[1], product[2],
            customer[0], customer[1], customer[2], customer[3], customer[4],
            random.randint(1, 12),
            product[3],
        ])
    return rows


def write_csv(name: str, header: list[str], rows: list[list]) -> None:
    path = OUT_DIR / name
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")


def make_customers() -> None:
    """Customer master — includes a few missing emails to exercise profiling."""
    header = ["customer_id", "customer_name", "email", "country", "region",
              "segment", "signup_date", "lifetime_value"]
    regions = {"United States": "Americas", "Canada": "Americas",
               "United Kingdom": "EMEA", "Germany": "EMEA", "Norway": "EMEA",
               "Australia": "APAC", "Singapore": "APAC"}
    rows = []
    for i, (cid, name, email, country, segment) in enumerate(CUSTOMERS * 5):
        cid = f"C-{2001 + i}"
        rows.append([
            cid, f"{name} {i // len(CUSTOMERS) + 1}" if i >= len(CUSTOMERS) else name,
            "" if i % 11 == 7 else email,  # some missing emails
            country, regions[country], segment,
            (date(2024, 1, 1) + timedelta(days=random.randint(0, 700))).isoformat(),
            round(random.uniform(500, 90000), 2),
        ])
    write_csv("customers.csv", header, rows)


def make_products() -> None:
    header = ["product_id", "product_name", "category", "unit_price",
              "unit_cost", "stock_qty", "is_active"]
    rows = [
        [pid, name, category, price, round(price * random.uniform(0.45, 0.7), 2),
         random.randint(0, 800), random.random() > 0.05]
        for pid, name, category, price in PRODUCTS
    ]
    write_csv("products.csv", header, rows)


def make_orders_payments() -> None:
    """Order headers + matching payment transactions."""
    order_header = ["order_id", "order_date", "customer_id", "region",
                    "payment_method", "order_status", "item_count", "order_total"]
    payment_header = ["payment_id", "order_id", "payment_date", "method",
                      "amount", "currency", "status"]
    regions = ["Americas", "EMEA", "APAC"]
    methods = ["credit_card", "bank_transfer", "paypal", "invoice"]
    orders, payments = [], []
    for i in range(320):
        order_id = f"SO-{40000 + i:05d}"
        order_date = date(2026, 4, 1) + timedelta(days=random.randint(0, 80))
        total = round(random.uniform(40, 6500), 2)
        status = random.choices(
            ["completed", "shipped", "pending", "cancelled"], weights=[70, 15, 10, 5]
        )[0]
        orders.append([
            order_id, order_date.isoformat(),
            random.choice(CUSTOMERS)[0], random.choice(regions),
            random.choice(methods), status,
            random.randint(1, 6), total,
        ])
        if status != "cancelled":
            payments.append([
                f"PAY-{600000 + i}", order_id,
                (order_date + timedelta(days=random.randint(0, 5))).isoformat(),
                random.choice(methods), total, "USD",
                random.choices(["completed", "pending", "failed"], weights=[90, 6, 4])[0],
            ])
    write_csv("orders.csv", order_header, orders)
    write_csv("payments.csv", payment_header, payments)


def make_web_events() -> None:
    """Clickstream with weekly seasonality — good for trend/forecast demos."""
    header = ["event_id", "event_time", "user_id", "session_id", "event_type",
              "page", "device", "country", "duration_ms"]
    event_types = ["page_view", "search", "add_to_cart", "checkout", "purchase"]
    pages = ["/", "/products", "/pricing", "/docs", "/checkout", "/blog"]
    rows = []
    start = datetime(2026, 6, 1, 0, 0, 0)
    event_no = 0
    for day_offset in range(30):
        day = start + timedelta(days=day_offset)
        base = 90 if day.isoweekday() < 6 else 40  # quieter weekends
        for _ in range(base + random.randint(-15, 15)):
            event_no += 1
            rows.append([
                f"EV-{event_no:07d}",
                (day + timedelta(minutes=random.randint(0, 1439))).isoformat(timespec="seconds"),
                f"U-{random.randint(1, 400):04d}",
                f"S-{random.randint(1, 1500):05d}",
                random.choices(event_types, weights=[58, 16, 12, 8, 6])[0],
                random.choice(pages),
                random.choices(["desktop", "mobile", "tablet"], weights=[55, 38, 7])[0],
                random.choice(CUSTOMERS)[3],
                random.randint(300, 180_000),
            ])
    write_csv("web_events.csv", header, rows)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    # --- Q1 CSV, with data-quality issues baked in -----------------------
    rows = make_rows(date(2026, 1, 2), date(2026, 3, 31), 10000, 380)
    rows += random.sample(rows, 12)  # exact duplicates -> removed by dedup
    # invalid rows -> rejected by validation
    rows.append(["SO-19998", "2026-02-30", "P-1003", "Flux 27\" Monitor", "Electronics",
                 "C-2001", "Acme Robotics", "ops@acmerobotics.com", "United States",
                 "Enterprise", 2, 289.99])                        # impossible date
    rows.append(["SO-19999", "2026-02-11", "P-1004", "Torrent Mechanical Keyboard",
                 "Electronics", "C-2003", "Cinder Analytics", "finance@cinder.ai",
                 "United Kingdom", "SMB", -3, 129.50])            # negative quantity
    rows.append(["", "2026-01-15", "P-1005", "Drift Wireless Mouse", "Electronics",
                 "C-2005", "Ember Studio", "hello@emberstudio.co", "Australia",
                 "Startup", 1, 59.99])                            # missing order_id
    random.shuffle(rows)

    csv_path = OUT_DIR / "sales_2026_q1.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(HEADER)
        writer.writerows(rows)
    print(f"wrote {csv_path} ({len(rows)} rows incl. dupes/invalid)")

    # --- April JSON (clean) ------------------------------------------------
    april = make_rows(date(2026, 4, 1), date(2026, 4, 30), 20000, 140)
    json_path = OUT_DIR / "sales_2026_april.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump([dict(zip(HEADER, row)) for row in april], f, indent=2)
    print(f"wrote {json_path} ({len(april)} records)")

    # --- supporting domains ------------------------------------------------
    make_customers()
    make_products()
    make_orders_payments()
    make_web_events()


if __name__ == "__main__":
    main()
