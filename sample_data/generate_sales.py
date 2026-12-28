"""Genera CSVs de ventas de tiendas: válidos en good/ e inválidos en bad/."""
import argparse
import csv
import random
from datetime import date, datetime, time, timedelta
from pathlib import Path

COLUMNS = [
    "transaction_id", "store_id", "sale_ts", "product_id", "product_name",
    "category", "quantity", "unit_price", "payment_method",
]
STORES = ["S001", "S002", "S003"]
PRODUCTS = [
    ("P001", "Remera basica", "Indumentaria", 15.00),
    ("P002", "Jean recto", "Indumentaria", 48.00),
    ("P003", "Zapatillas urbanas", "Calzado", 82.50),
    ("P004", "Botas de cuero", "Calzado", 120.00),
    ("P005", "Auriculares bluetooth", "Electronica", 39.90),
    ("P006", "Cargador USB-C", "Electronica", 18.75),
    ("P007", "Lampara de mesa", "Hogar", 27.30),
    ("P008", "Set de toallas", "Hogar", 22.00),
]
PAYMENTS = ["cash", "credit", "debit"]


def make_rows(rng, store_id, day, count):
    rows = []
    for i in range(1, count + 1):
        product_id, name, category, price = rng.choice(PRODUCTS)
        sold_at = datetime.combine(day, time(9)) + timedelta(seconds=rng.randrange(12 * 3600))
        rows.append({
            "transaction_id": f"{store_id}-{day:%Y%m%d}-{i:05d}",
            "store_id": store_id,
            "sale_ts": sold_at.isoformat(),
            "product_id": product_id,
            "product_name": name,
            "category": category,
            "quantity": rng.randint(1, 5),
            "unit_price": f"{price:.2f}",
            "payment_method": rng.choice(PAYMENTS),
        })
    return rows


def write_csv(path, rows, columns=COLUMNS):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, columns, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", type=date.fromisoformat, default=date.today() - timedelta(days=1))
    parser.add_argument("--rows", type=int, default=200, help="filas por archivo válido")
    parser.add_argument("--out", type=Path, default=Path(__file__).parent)
    args = parser.parse_args()
    if args.rows < 1:
        parser.error("--rows debe ser mayor que 0")

    # La misma fecha produce siempre los mismos datos.
    rng = random.Random(args.date.toordinal())
    manifest = []

    def save(folder, name, rows, reason="", columns=COLUMNS):
        write_csv(args.out / folder / name, rows, columns)
        manifest.append({
            "file": f"{folder}/{name}", "rows": len(rows),
            "expected": "rejected" if reason else "accepted", "reason": reason,
        })

    for store in STORES:
        rows = make_rows(rng, store, args.date, args.rows)
        save("good", f"sales_{store}_{args.date}.csv", rows)

    def bad(store, reason, change=None, columns=COLUMNS, count=20):
        rows = make_rows(rng, store, args.date, count)
        if change:
            change(rows)
        save("bad", f"sales_{store}_{args.date}.csv", rows, reason, columns)

    bad("S901", "falta la columna unit_price", columns=[c for c in COLUMNS if c != "unit_price"])
    bad("S902", "cantidad negativa", lambda r: r[4].update(quantity=-3))
    bad("S903", "precio no numerico", lambda r: r[7].update(unit_price="N/A"))
    bad("S904", "transaction_id repetido", lambda r: r[9].update(transaction_id=r[8]["transaction_id"]))
    bad("S905", "archivo sin filas", count=0)
    bad("S906", "store_id no coincide con el nombre", lambda r: r[2].update(store_id="S001"))

    write_csv(args.out / "manifest.csv", manifest, ["file", "rows", "expected", "reason"])
    print(f"{len(manifest)} archivos generados en {args.out}")


if __name__ == "__main__":
    main()
