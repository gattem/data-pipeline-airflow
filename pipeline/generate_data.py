"""Generate synthetic telecom usage records (CDR-like) as daily CSV files.

All data is fake: random account ids and phone numbers, no real customer data.
"""
import argparse
import csv
import os
import random
from datetime import date, datetime, timedelta

USAGE_TYPES = {"VOICE": (30, 1800), "SMS": (1, 1), "DATA": (1_000, 500_000)}  # seconds / count / KB


def generate_day(day: date, out_dir: str, rows: int = 500, seed: int | None = None, dirty_ratio: float = 0.02) -> str:
    rnd = random.Random(seed)
    accounts = [f"ACC{1000 + i}" for i in range(50)]
    path = os.path.join(out_dir, f"usage_{day:%Y%m%d}.csv")
    os.makedirs(out_dir, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["record_id", "account_id", "msisdn", "usage_type", "quantity", "event_time"])
        for i in range(rows):
            utype = rnd.choice(list(USAGE_TYPES))
            lo, hi = USAGE_TYPES[utype]
            ts = datetime.combine(day, datetime.min.time()) + timedelta(seconds=rnd.randint(0, 86_399))
            row = [f"{day:%Y%m%d}-{i:06d}", rnd.choice(accounts), f"9{rnd.randint(100000000, 999999999)}",
                   utype, rnd.randint(lo, hi), ts.isoformat()]
            if rnd.random() < dirty_ratio:  # inject bad rows so the quality checks have work to do
                row[rnd.choice([1, 3, 4])] = rnd.choice(["", "UNKNOWN", "-5"])
            w.writerow(row)
    return path


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int, default=3)
    p.add_argument("--out", default="data/raw")
    a = p.parse_args()
    for d in range(a.days):
        print(generate_day(date.today() - timedelta(days=d + 1), a.out, seed=d))
