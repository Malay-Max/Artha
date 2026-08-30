from typing import Optional, Dict, Any, List
import sqlite3
from artha.server import mcp
from artha.db import get_db

@mcp.tool()
def artha__list_categories(type: Optional[str] = None) -> Dict[str, Any]:
    """
    List all categories, optionally filtered by type ('income' or 'expense').
    Returns them in a hierarchical structure: parent categories with their children nested.
    """
    try:
        with get_db() as db:
            if type:
                if type not in ('income', 'expense'):
                    return {"error": "Type must be 'income' or 'expense'"}
                cursor = db.execute("SELECT * FROM categories WHERE type = ? ORDER BY parent_id, name", (type,))
            else:
                cursor = db.execute("SELECT * FROM categories ORDER BY parent_id, name")
            
            rows = cursor.fetchall()
            
            categories = [dict(row) for row in rows]
            
            # Build hierarchy
            category_map = {cat['id']: {**cat, 'children': []} for cat in categories}
            
            root_categories = []
            
            for cat in categories:
                cat_dict = category_map[cat['id']]
                parent_id = cat['parent_id']
                if parent_id is None:
                    root_categories.append(cat_dict)
                else:
                    if parent_id in category_map:
                        category_map[parent_id]['children'].append(cat_dict)
                    else:
                        # Fallback if parent is missing or filtered out
                        root_categories.append(cat_dict)
                        
            return {"categories": root_categories}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def artha__create_category(name: str, type: str, parent_id: Optional[int] = None, icon: Optional[str] = None) -> Dict[str, Any]:
    """
    Create a new category.
    Type must be 'income' or 'expense'.
    """
    if type not in ('income', 'expense'):
        return {"error": "Type must be 'income' or 'expense'"}
        
    try:
        with get_db() as db:
            if parent_id is not None:
                cursor = db.execute("SELECT type FROM categories WHERE id = ?", (parent_id,))
                parent = cursor.fetchone()
                if not parent:
                    return {"error": "Parent category not found"}
                if parent['type'] != type:
                    return {"error": "Parent category type must match"}
                    
            cursor = db.execute(
                "INSERT INTO categories (name, type, parent_id, icon) VALUES (?, ?, ?, ?) RETURNING *",
                (name, type, parent_id, icon)
            )
            created = dict(cursor.fetchone())
            db.commit()
            return {"category": created}
    except sqlite3.IntegrityError as e:
        return {"error": f"Database integrity error: {str(e)}"}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def artha__update_category(category_id: int, name: Optional[str] = None, icon: Optional[str] = None) -> Dict[str, Any]:
    """
    Update category name and/or icon.
    """
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM categories WHERE id = ?", (category_id,))
            existing = cursor.fetchone()
            if not existing:
                return {"error": "Category not found"}
                
            new_name = name if name is not None else existing['name']
            new_icon = icon if icon is not None else existing['icon']
            
            cursor = db.execute(
                "UPDATE categories SET name = ?, icon = ? WHERE id = ? RETURNING *",
                (new_name, new_icon, category_id)
            )
            updated = dict(cursor.fetchone())
            db.commit()
            return {"category": updated}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def artha__delete_category(category_id: int) -> Dict[str, Any]:
    """
    Delete a category.
    Fails if category has transactions or children.
    """
    try:
        with get_db() as db:
            # Check for children
            cursor = db.execute("SELECT COUNT(*) as count FROM categories WHERE parent_id = ?", (category_id,))
            if cursor.fetchone()['count'] > 0:
                return {"error": "Cannot delete category with children. Delete children first."}
                
            # Check for transactions
            cursor = db.execute("SELECT COUNT(*) as count FROM transactions WHERE category_id = ?", (category_id,))
            if cursor.fetchone()['count'] > 0:
                return {"error": "Cannot delete category with transactions."}
                
            cursor = db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
            if cursor.rowcount == 0:
                return {"error": "Category not found"}
                
            db.commit()
            return {"message": "Category deleted successfully"}
    except Exception as e:
        return {"error": str(e)}
