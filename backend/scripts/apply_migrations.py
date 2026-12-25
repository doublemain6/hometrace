"""Apply this feature's additive migrations using backend/.env; never print credentials."""
import sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from app.db import engine

for filename in ("002_move_plans.sql", "003_ai_usage_precision.sql"):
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
