import argparse
import glob
import logging

from pipeline.config import DB_URL, RAW_DIR
from pipeline.etl import run

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(description="Load daily usage CSVs into PostgreSQL")
    p.add_argument("--pattern", default=f"{RAW_DIR}/usage_*.csv")
    p.add_argument("--db", default=DB_URL)
    a = p.parse_args()
    for f in sorted(glob.glob(a.pattern)):
        print(f, run(f, a.db))
