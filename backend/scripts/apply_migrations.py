"""Apply this feature's additive migrations using backend/.env; never print credentials."""
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from app.db import engine

for filename in ("002_move_plans.sql", "003_ai_usage_precision.sql", "004_map_item_placements.sql"):
    sql = (root / "migrations" / filename).read_text(encoding="utf-8")
    connection = engine.raw_connection()
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql)
        connection.commit()
        print("Applied: " + filename)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()

# Preserve IDs and historical paths while adopting legacy disconnected spaces.
from sqlalchemy import select
from app.db import SessionLocal
from app.models.core import Household
from app.services.household_root import ensure_root
from app.services.idempotency import lock_household
with SessionLocal() as db:
    for household_id in db.scalars(select(Household.id)):
        lock_household(db, household_id)
        ensure_root(db, household_id)
    db.commit()
print("Normalized household root spaces")
