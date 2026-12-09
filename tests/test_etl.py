from datetime import date

import pandas as pd
import pytest
from sqlalchemy import create_engine, text

from pipeline.etl import run, transform, validate
from pipeline.generate_data import generate_day


def _df(rows):
    return pd.DataFrame(rows, columns=["record_id", "account_id", "msisdn", "usage_type", "quantity", "event_time"])


def test_validate_rejects_bad_rows_and_duplicates():
    df = _df([
        ["1", "ACC1", "9", "SMS", "1", "2026-01-01T10:00:00"],
        ["1", "ACC1", "9", "SMS", "1", "2026-01-01T10:00:00"],      # duplicate
        ["2", "", "9", "SMS", "1", "2026-01-01T10:00:00"],          # no account
        ["3", "ACC2", "9", "FAX", "1", "2026-01-01T10:00:00"],      # bad type
        ["4", "ACC2", "9", "VOICE", "-5", "2026-01-01T10:00:00"],   # negative
    ])
    good, bad, rep = validate(df)
    assert (rep.valid, rep.rejected, rep.duplicates) == (1, 3, 1)


def test_transform_aggregates_and_prices():
    good, _, _ = validate(_df([
        ["1", "ACC1", "9", "VOICE", "60", "2026-01-01T10:00:00"],
        ["2", "ACC1", "9", "VOICE", "40", "2026-01-01T11:00:00"],
    ]))
    out = transform(good)
    assert out.iloc[0]["events"] == 2 and out.iloc[0]["quantity"] == 100 and out.iloc[0]["amount"] == 2.0


def test_run_is_idempotent(tmp_path):
    path = generate_day(date(2026, 1, 1), str(tmp_path), rows=200, seed=1)
    db = f"sqlite:///{tmp_path}/t.db"
    run(path, db)
    run(path, db)  # re-run must not duplicate rows
    with create_engine(db).connect() as c:
        n = c.execute(text("SELECT COUNT(*) FROM daily_usage")).scalar()
        keys = c.execute(text("SELECT COUNT(DISTINCT account_id||usage_date||usage_type) FROM daily_usage")).scalar()
        rej = c.execute(text("SELECT COUNT(*) FROM rejected_usage")).scalar()
        rej_unique = c.execute(text("SELECT COUNT(DISTINCT record_id) FROM rejected_usage")).scalar()
    assert n == keys > 0
    assert rej == rej_unique


def test_quality_gate_fails_on_dirty_file(tmp_path):
    path = generate_day(date(2026, 1, 2), str(tmp_path), rows=100, seed=2, dirty_ratio=0.5)
    with pytest.raises(ValueError, match="quality gate"):
        run(path, f"sqlite:///{tmp_path}/t.db")
