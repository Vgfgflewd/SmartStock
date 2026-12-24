"""
Перенос данных из локальной SQLite-базы в PostgreSQL.
Запускать из папки проекта после заполнения .env:
    python migrate_sqlite_to_postgres.py
Исходный файл SQLite не изменяется.
"""
import os
os.environ["SMARTSTOCK_SKIP_SEED"] = "1"

import sqlite3
from datetime import datetime
from pathlib import Path

from sqlalchemy import text
from app import app, db, Category, Product, Operation, Setting

BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = BASE_DIR / "database" / "smartstock.db"

def parse_dt(value):
    if not value:
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))

if not SQLITE_PATH.exists():
    raise SystemExit(f"SQLite database not found: {SQLITE_PATH}")

with app.app_context():
    # Confirm that the target is PostgreSQL and that it is empty.
    if db.engine.dialect.name != "postgresql":
        raise SystemExit("DATABASE_URL must point to PostgreSQL before migration.")
    db.create_all()

    target_counts = {
        "categories": Category.query.count(),
        "products": Product.query.count(),
        "operations": Operation.query.count(),
        "settings": Setting.query.count(),
    }
    if any(target_counts.values()):
        raise SystemExit(
            "Target PostgreSQL database is not empty. "
            f"Current rows: {target_counts}. Migration stopped to avoid duplicates."
        )

    source = sqlite3.connect(str(SQLITE_PATH))
    source.row_factory = sqlite3.Row
    try:
        cats = source.execute("SELECT * FROM categories ORDER BY id").fetchall()
        products = source.execute("SELECT * FROM products ORDER BY id").fetchall()
        operations = source.execute("SELECT * FROM operations ORDER BY id").fetchall()
        settings = source.execute("SELECT * FROM settings ORDER BY id").fetchall()

        db.session.add_all([
            Category(id=r["id"], name=r["name"]) for r in cats
        ])
        db.session.flush()

        db.session.add_all([
            Product(
                id=r["id"], name=r["name"], sku=r["sku"],
                category_id=r["category_id"], price=r["price"],
                quantity=r["quantity"], min_quantity=r["min_quantity"],
                created_at=parse_dt(r["created_at"])
            ) for r in products
        ])
        db.session.flush()

        db.session.add_all([
            Operation(
                id=r["id"], product_id=r["product_id"],
                operation_type=r["operation_type"], quantity=r["quantity"],
                note=r["note"] or "", created_at=parse_dt(r["created_at"])
            ) for r in operations
        ])
        db.session.add_all([
            Setting(id=r["id"], key=r["key"], value=r["value"])
            for r in settings
        ])
        db.session.commit()

        # Advance PostgreSQL identity sequences after preserving original IDs.
        for table in ("categories", "products", "operations", "settings"):
            db.session.execute(text(
                f"SELECT setval(pg_get_serial_sequence('{table}', 'id'), "
                f"COALESCE((SELECT MAX(id) FROM {table}), 1), "
                f"(SELECT MAX(id) IS NOT NULL FROM {table}))"
            ))
        db.session.commit()
        print("Migration completed successfully.")
        print(f"Categories: {len(cats)}")
        print(f"Products:   {len(products)}")
        print(f"Operations: {len(operations)}")
        print(f"Settings:   {len(settings)}")
        print("The original SQLite database was not changed.")
    except Exception:
        db.session.rollback()
        raise
    finally:
        source.close()
