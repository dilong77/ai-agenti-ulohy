"""Vytvorí ukážkovú DB e-shopu (eshop.db, SQLite). Dáta sú vymyslené, značky skutočné (kvôli Wikipédii)."""
import sqlite3
from pathlib import Path

PRODUKTY = [  # (sku, name, category, brand, price, stock)
    ("EL-001", "MX Master 3S mouse", "Electronics", "Logitech", 99.9, 42),
    ("EL-002", "K380 keyboard", "Electronics", "Logitech", 39.9, 120),
    ("EL-003", "C920 webcam", "Electronics", "Logitech", 79.0, 15),
    ("EL-004", "Galaxy Buds2", "Electronics", "Samsung", 129.0, 30),
    ("EL-005", "T7 SSD 1 TB", "Electronics", "Samsung", 109.0, 25),
    ("EL-006", "WH-1000XM5 headphones", "Electronics", "Sony", 349.0, 8),
    ("SP-001", "Pegasus 41 running shoes", "Sport", "Nike", 139.0, 22),
    ("SP-002", "Dri-FIT T-shirt", "Sport", "Nike", 29.0, 80),
    ("SP-003", "Ultraboost Light", "Sport", "Adidas", 179.0, 12),
    ("SP-004", "Tiro track pants", "Sport", "Adidas", 49.0, 40),
    ("SP-005", "Forerunner 265", "Sport", "Garmin", 449.0, 6),
    ("HO-001", "Moka Express 6 cups", "Home", "Bialetti", 39.0, 35),
    ("HO-002", "Kallax shelf 2x4", "Home", "IKEA", 89.0, 10),
    ("HO-003", "V15 Detect vacuum", "Home", "Dyson", 699.0, 4),
]


def main(path: Path = Path(__file__).with_name("eshop.db")) -> None:
    path.unlink(missing_ok=True)
    with sqlite3.connect(path) as c:
        c.execute("CREATE TABLE products (id INTEGER PRIMARY KEY, sku TEXT UNIQUE, name TEXT, category TEXT, "
                  "brand TEXT, price REAL, stock INTEGER)")
        c.executemany("INSERT INTO products (sku, name, category, brand, price, stock) VALUES (?,?,?,?,?,?)", PRODUKTY)
    print(f"{path}: {len(PRODUKTY)} produktov")


if __name__ == "__main__":
    main()
