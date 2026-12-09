import os

DB_URL = os.getenv("PIPELINE_DB_URL", "postgresql+psycopg2://pipeline:pipeline@localhost:5432/telecom")
RAW_DIR = os.getenv("PIPELINE_RAW_DIR", "data/raw")
