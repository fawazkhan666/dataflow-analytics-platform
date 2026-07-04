"""Simulated external API sources.

Each source pretends to be a third-party system the platform pulls data from
(an orders API, a payments provider, a web-analytics export). Pulling a source
generates a fresh batch of realistic records server-side and drops it into the
normal ingestion flow — same raw zone, same ETL, same catalog — with
`source_type = api` so the UI can distinguish pulls from uploads.
"""
import csv
import io
import random
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from app.services.exceptions import ValidationError

_PRODUCTS = [
    ("P-1001", "Aurora Standing Desk", "Furniture", 549.00),
    ("P-1002", "Nimbus Ergonomic Chair", "Furniture", 329.00),
    ("P-1003", 'Flux 27" Monitor', "Electronics", 289.99),
    ("P-1004", "Torrent Mechanical Keyboard", "Electronics", 129.50),
    ("P-1005", "Drift Wireless Mouse", "Electronics", 59.99),
    ("P-1006", "Summit Laptop Stand", "Accessories", 79.00),
    ("P-1007", "Haven Desk Lamp", "Accessories", 45.25),
    ("P-1008", "Pulse USB-C Dock", "Electronics", 199.00),
    ("P-1009", "Cove Acoustic Panel", "Office Supplies", 89.00),
    ("P-1010", "Ridge Notebook Set", "Office Supplies", 24.99),
]

_CUSTOMERS = [
    ("C-2001", "Acme Robotics", "ops@acmerobotics.com", "United States", "Enterprise"),
    ("C-2002", "Borealis Labs", "purchasing@borealislabs.io", "Canada", "Startup"),
    ("C-2003", "Cinder Analytics", "finance@cinder.ai", "United Kingdom", "SMB"),
    ("C-2004", "Deltawave GmbH", "einkauf@deltawave.de", "Germany", "Enterprise"),
    ("C-2005", "Ember Studio", "hello@emberstudio.co", "Australia", "Startup"),
    ("C-2006", "Fjord Systems", "it@fjordsystems.no", "Norway", "SMB"),
    ("C-2007", "Glacier Health", "procurement@glacierhealth.com", "United States", "Enterprise"),
    ("C-2008", "Harbor Fintech", "admin@harborfin.tech", "Singapore", "Startup"),
]

_PAYMENT_METHODS = ["credit_card", "bank_transfer", "paypal", "invoice"]
_EVENT_TYPES = ["page_view", "search", "add_to_cart", "checkout", "purchase", "signup"]
_PAGES = ["/", "/products", "/pricing", "/docs", "/checkout", "/account", "/blog"]
_DEVICES = ["desktop", "mobile", "tablet"]


def _to_csv(header: list[str], rows: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8")


def _generate_sales(records: int, rng: random.Random) -> bytes:
    """Order lines matching the sales schema contract — flows to the star schema."""
    header = [
        "order_id", "order_date", "product_id", "product_name", "category",
        "customer_id", "customer_name", "email", "country", "segment",
        "quantity", "unit_price",
    ]
    start = date.today() - timedelta(days=90)
    first_order = rng.randint(30000, 80000)
    rows = []
    for i in range(records):
        product = rng.choice(_PRODUCTS)
        customer = rng.choice(_CUSTOMERS)
        order_date = start + timedelta(days=rng.randint(0, 89))
        rows.append([
            f"SO-{first_order + i:05d}", order_date.isoformat(),
            product[0], product[1], product[2],
            customer[0], customer[1], customer[2], customer[3], customer[4],
            rng.randint(1, 12), product[3],
        ])
    return _to_csv(header, rows)


def _generate_payments(records: int, rng: random.Random) -> bytes:
    header = [
        "payment_id", "order_id", "payment_date", "method",
        "amount", "currency", "status",
    ]
    start = date.today() - timedelta(days=60)
    rows = []
    for _ in range(records):
        status = rng.choices(
            ["completed", "pending", "failed", "refunded"], weights=[86, 6, 5, 3]
        )[0]
        rows.append([
            f"PAY-{rng.randint(100000, 999999)}",
            f"SO-{rng.randint(10000, 99999)}",
            (start + timedelta(days=rng.randint(0, 59))).isoformat(),
            rng.choice(_PAYMENT_METHODS),
            round(rng.uniform(20, 4000), 2),
            "USD",
            status,
        ])
    return _to_csv(header, rows)


def _generate_web_events(records: int, rng: random.Random) -> bytes:
    """Clickstream export with a weekly seasonality pattern (nice to forecast)."""
    header = [
        "event_id", "event_time", "user_id", "session_id",
        "event_type", "page", "device", "country", "duration_ms",
    ]
    now = datetime.now(UTC)
    rows = []
    for i in range(records):
        event_time = now - timedelta(
            days=rng.randint(0, 29), hours=rng.randint(0, 23), minutes=rng.randint(0, 59)
        )
        # weekends are quieter: resample ~40% of weekend events onto weekdays
        if event_time.isoweekday() >= 6 and rng.random() < 0.4:
            event_time -= timedelta(days=rng.choice([2, 3]))
        rows.append([
            f"EV-{i:07d}",
            event_time.isoformat(timespec="seconds"),
            f"U-{rng.randint(1, 400):04d}",
            f"S-{rng.randint(1, 1500):05d}",
            rng.choices(_EVENT_TYPES, weights=[55, 15, 12, 8, 6, 4])[0],
            rng.choice(_PAGES),
            rng.choices(_DEVICES, weights=[55, 38, 7])[0],
            rng.choice(_CUSTOMERS)[3],
            rng.randint(300, 180_000),
        ])
    return _to_csv(header, rows)


@dataclass(frozen=True)
class SampleSource:
    id: str
    name: str
    description: str
    default_records: int
    generate: callable


SAMPLE_SOURCES: dict[str, SampleSource] = {
    source.id: source
    for source in [
        SampleSource(
            id="sales_api",
            name="Sales Orders API",
            description="Order lines from the ERP — matches the sales contract and "
            "flows all the way into the star schema.",
            default_records=400,
            generate=_generate_sales,
        ),
        SampleSource(
            id="payments_api",
            name="Payments Provider API",
            description="Payment transactions with method, currency, and status.",
            default_records=300,
            generate=_generate_payments,
        ),
        SampleSource(
            id="web_events_api",
            name="Web Analytics Export",
            description="Clickstream events over the last 30 days with weekly "
            "seasonality — good for time-series insights.",
            default_records=1200,
            generate=_generate_web_events,
        ),
    ]
}


def pull_from_source(source_id: str, records: int | None = None) -> tuple[str, bytes]:
    """Simulate one API pull. Returns (filename, csv payload)."""
    source = SAMPLE_SOURCES.get(source_id)
    if source is None:
        raise ValidationError(
            f"Unknown source '{source_id}'. Available: {', '.join(SAMPLE_SOURCES)}"
        )
    count = records or source.default_records
    if not 1 <= count <= 20_000:
        raise ValidationError("records must be between 1 and 20000")
    rng = random.Random()  # fresh entropy — every pull is a new batch
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    return f"{source_id}_{stamp}.csv", source.generate(count, rng)
