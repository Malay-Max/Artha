from typing import Optional
from artha.app import mcp
from artha.db import get_db

@mcp.tool()
def create_person(name: str, phone: Optional[str] = None, notes: Optional[str] = None) -> dict:
    """Create a new person."""
    try:
        with get_db() as db:
            # Check for existing person with same name (case-insensitive)
            cursor = db.cursor()
            cursor.execute("SELECT * FROM people WHERE LOWER(name) = LOWER(?)", (name,))
            existing = cursor.fetchone()
            if existing:
                return {"person": dict(existing), "note": "Person already exists"}

            cursor.execute(
                "INSERT INTO people (name, phone, notes) VALUES (?, ?, ?)",
                (name, phone, notes)
            )
            db.commit()
            person_id = cursor.lastrowid
            cursor.execute("SELECT * FROM people WHERE id = ?", (person_id,))
            person = dict(cursor.fetchone())
            return {"person": person}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def list_people() -> dict:
    """Return all people with their net balance (sum of debts.amount)."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            cursor.execute("""
                SELECT p.id, p.name, p.phone, p.notes,
                       COALESCE(SUM(d.amount), 0) AS net_balance
                FROM people p
                LEFT JOIN debts d ON p.id = d.person_id
                GROUP BY p.id
            """)
            people = [dict(row) for row in cursor.fetchall()]
            return {"count": len(people), "people": people}
    except Exception as e:
        return {"error": str(e)}
