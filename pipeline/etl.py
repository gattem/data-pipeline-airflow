"""Extract -> validate -> transform -> load for daily usage files."""
from dataclasses import dataclass
import logging

import pandas as pd
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import Engine

log = logging.getLogger(__name__)

VALID_TYPES = {"VOICE", "SMS", "DATA"}
RATES = {"VOICE": 0.02, "SMS": 0.50, "DATA": 0.0001}  # price per second / message / KB


@dataclass
class QualityReport:
    total: int
    valid: int
    rejected: int
    duplicates: int

    @property
    def reject_ratio(self) -> float:
        return self.rejected / self.total if self.total else 0.0


def extract(path: str) -> pd.DataFrame:
    return pd.read_csv(path, dtype=str)


def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, QualityReport]:
    total = len(df)
    dupes = df.duplicated(subset="record_id")
    df = df[~dupes].copy()
    qty = pd.to_numeric(df["quantity"], errors="coerce")
    ts = pd.to_datetime(df["event_time"], errors="coerce")
    ok = (
        df["account_id"].fillna("").str.match(r"^ACC\d+$")
        & df["usage_type"].isin(VALID_TYPES)
        & qty.gt(0)
        & ts.notna()
    )
    good = df[ok].assign(quantity=qty[ok].astype("int64"), event_time=ts[ok])
    bad = df[~ok]
    report = QualityReport(total=total, valid=len(good), rejected=len(bad), duplicates=int(dupes.sum()))
    return good, bad, report


def transform(df: pd.DataFrame) -> pd.DataFrame:
    df = df.assign(usage_date=df["event_time"].dt.date,
                   amount=df["quantity"] * df["usage_type"].map(RATES))
    out = (df.groupby(["account_id", "usage_date", "usage_type"], as_index=False)
             .agg(events=("record_id", "count"), quantity=("quantity", "sum"), amount=("amount", "sum")))
    out["amount"] = out["amount"].round(2)
    return out


def load(df: pd.DataFrame, rejected: pd.DataFrame, engine: Engine, source: str) -> None:
    """Idempotent load: replace the dates and the source file being loaded (safe to re-run)."""
    dates = sorted({str(d) for d in df["usage_date"]})
    with engine.begin() as conn:
        conn.execute(text("""CREATE TABLE IF NOT EXISTS daily_usage (
            account_id VARCHAR(20), usage_date DATE, usage_type VARCHAR(10),
            events INTEGER, quantity BIGINT, amount NUMERIC(12,2),
            PRIMARY KEY (account_id, usage_date, usage_type))"""))
        for d in dates:
            conn.execute(text("DELETE FROM daily_usage WHERE usage_date = :d"), {"d": d})
        df.to_sql("daily_usage", conn, if_exists="append", index=False)
        if inspect(conn).has_table("rejected_usage"):
            conn.execute(text("DELETE FROM rejected_usage WHERE source_file = :s"), {"s": source})
        if len(rejected):
            rejected.assign(source_file=source).to_sql("rejected_usage", conn, if_exists="append", index=False)


def run(path: str, db_url: str, max_reject_ratio: float = 0.05) -> QualityReport:
    raw = extract(path)
    good, bad, report = validate(raw)
    log.info("%s: %s", path, report)
    if report.reject_ratio > max_reject_ratio:
        raise ValueError(f"Data quality gate failed: {report.reject_ratio:.1%} rows rejected in {path}")
    load(transform(good), bad, create_engine(db_url), source=path)
    return report
