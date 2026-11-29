
import sys
from pathlib import Path

from sqlalchemy import inspect, text

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.db.database import engine


NEW_COLUMNS = {
    "semantic_similarity": "FLOAT",
    "faithfulness_score": "FLOAT",
    "supported_claims": "INTEGER",
    "contradicted_claims": "INTEGER",
    "unverifiable_claims": "INTEGER",
    "faithfulness_claims": "JSON",
    "diagnosis": "JSON",
}


def main():
    inspector = inspect(engine)

    table_name = "live_evaluation_results"

    if table_name not in inspector.get_table_names():
        raise RuntimeError(
            f"Table '{table_name}' does not exist. "
            "Start the backend to initialize the database first."
        )

    existing = {
        column["name"]
        for column in inspector.get_columns(table_name)
    }

    with engine.begin() as connection:
        for name, sql_type in NEW_COLUMNS.items():
            if name in existing:
                print(f"Already exists: {name}")
                continue

            connection.execute(
                text(
                    f"ALTER TABLE {table_name} "
                    f"ADD COLUMN {name} {sql_type}"
                )
            )

            print(f"Added column: {name}")

    print("Advanced evaluation migration complete.")


if __name__ == "__main__":
    main()
