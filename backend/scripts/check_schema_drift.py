"""Compare the ORM models with the real database schema (column level).

Why: the kolonnen table has the column "kolonnenführer_id" (umlaut, from the
hand-written initial SQL) while the model declares kolonnenfuehrer_id. Every
query on that model failed with 'column kolonnen.kolonnenfuehrer_id does not
exist' - only the first real browser run hit it. Unit tests cannot see this
class of drift because they never talk to the database.

Runs inside the backend container with the app's DATABASE_URL (read only):
    python /tmp/check_schema_drift.py            -> report, exit 1 on drift
    python /tmp/check_schema_drift.py --json     -> machine readable
"""
import asyncio
import json
import sys

sys.path.insert(0, "/app")


async def collect() -> dict:
    from sqlalchemy import text

    import app.models  # noqa: F401 - registers every table on Base.metadata
    from app.db.database import Base, close_db, get_engine, init_db

    await init_db()
    engine = get_engine()
    result: dict = {"tables": {}, "model_only_tables": [], "db_only_tables": []}
    try:
        async with engine.connect() as conn:
            db_columns: dict[str, set[str]] = {}
            for table_name, column_name in await conn.execute(
                text(
                    "SELECT table_name, column_name FROM information_schema.columns "
                    "WHERE table_schema = 'public'"
                )
            ):
                db_columns.setdefault(table_name, set()).add(column_name)

            for name, table in sorted(Base.metadata.tables.items()):
                if name not in db_columns:
                    result["model_only_tables"].append(name)
                    continue
                model_cols = {column.name for column in table.columns}
                in_db = db_columns[name]
                missing = sorted(model_cols - in_db)
                extra = sorted(in_db - model_cols)
                if missing or extra:
                    result["tables"][name] = {"missing_in_db": missing, "not_in_model": extra}

            result["db_only_tables"] = sorted(set(db_columns) - set(Base.metadata.tables))
    finally:
        await close_db()
    return result


def main() -> int:
    report = asyncio.run(collect())
    if "--json" in sys.argv:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    else:
        if report["model_only_tables"]:
            # informational: a model without a table only fails once something
            # queries it (the route sweep in e2e_smoke.py covers that)
            print("Tabellen nur im Modell (nicht registriert / nicht angelegt):", ", ".join(report["model_only_tables"]))
        if report["db_only_tables"]:
            print("Tabellen nur in der DB (kein Modell):", ", ".join(report["db_only_tables"]))
        if not report["tables"]:
            print("SPALTEN: Modell und Datenbank stimmen ueberein")
        for name, diff in report["tables"].items():
            for column in diff["missing_in_db"]:
                print(f"SPALTE FEHLT IN DER DB: {name}.{column}   (Modell erwartet sie)")
            for column in diff["not_in_model"]:
                print(f"Spalte nicht im Modell (unproblematisch, wenn bewusst): {name}.{column}")
        # gate: columns the model expects but the database lacks break every
        # query on that table; the other two categories are informational
        drift = any(diff["missing_in_db"] for diff in report["tables"].values())
        print("ERGEBNIS:", "DRIFT" if drift else "OK")
        return 1 if drift else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
