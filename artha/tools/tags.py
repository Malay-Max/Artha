from typing import Dict, Any
import sqlite3
from artha.server import mcp
from artha.db import get_db

@mcp.tool()
def artha__list_tags() -> Dict[str, Any]:
    """
    Return all tags with usage count (how many transactions use each tag).
    Ordered by usage count DESC.
    """
    try:
        with get_db() as db:
            cursor = db.execute('''
                SELECT t.id, t.name, COUNT(tt.transaction_id) as usage_count
                FROM tags t
                LEFT JOIN transaction_tags tt ON t.id = tt.tag_id
                GROUP BY t.id, t.name
                ORDER BY usage_count DESC, t.name ASC
            ''')
            rows = cursor.fetchall()
            return {"tags": [dict(row) for row in rows]}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def artha__create_tag(name: str) -> Dict[str, Any]:
    """
    Create a new tag (name must be unique, case-insensitive).
    If tag already exists, returns the existing one.
    """
    name_lower = name.strip().lower()
    if not name_lower:
        return {"error": "Tag name cannot be empty"}
        
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM tags WHERE name = ?", (name_lower,))
            existing = cursor.fetchone()
            
            if existing:
                return {"tag": dict(existing)}
                
            cursor = db.execute(
                "INSERT INTO tags (name) VALUES (?) RETURNING *",
                (name_lower,)
            )
            created = dict(cursor.fetchone())
            db.commit()
            return {"tag": created}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def artha__delete_tag(tag_id: int) -> Dict[str, Any]:
    """
    Delete the tag and all its associations in transaction_tags.
    """
    try:
        with get_db() as db:
            # Delete associations first
            db.execute("DELETE FROM transaction_tags WHERE tag_id = ?", (tag_id,))
            
            # Delete the tag
            cursor = db.execute("DELETE FROM tags WHERE id = ?", (tag_id,))
            
            if cursor.rowcount == 0:
                db.rollback()
                return {"error": "Tag not found"}
                
            db.commit()
            return {"message": "Tag deleted successfully"}
    except Exception as e:
        db.rollback()
        return {"error": str(e)}
