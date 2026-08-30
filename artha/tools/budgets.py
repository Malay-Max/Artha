from datetime import date, datetime, timedelta
import calendar
from typing import Optional
from artha.app import mcp
from artha.db import get_db

@mcp.tool()
def set_budget(monthly_limit: float, category_id: Optional[int] = None, month: Optional[int] = None, year: Optional[int] = None) -> dict:
    """Set a budget for a category or overall for a specific month and year."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            # Check if budget exists
            if category_id is None:
                cursor.execute("SELECT id FROM budgets WHERE category_id IS NULL AND month = ? AND year = ?", (month, year))
            else:
                cursor.execute("SELECT id FROM budgets WHERE category_id = ? AND month = ? AND year = ?", (category_id, month, year))
                
            row = cursor.fetchone()
            
            if row:
                budget_id = row['id']
                cursor.execute("UPDATE budgets SET monthly_limit = ? WHERE id = ?", (monthly_limit, budget_id))
            else:
                if category_id is None:
                    cursor.execute("INSERT INTO budgets (monthly_limit, month, year) VALUES (?, ?, ?)", (monthly_limit, month, year))
                else:
                    cursor.execute("INSERT INTO budgets (monthly_limit, category_id, month, year) VALUES (?, ?, ?, ?)", (monthly_limit, category_id, month, year))
                budget_id = cursor.lastrowid
                
            db.commit()
            
            cursor.execute("SELECT * FROM budgets WHERE id = ?", (budget_id,))
            new_budget = dict(cursor.fetchone())
            return {"status": "success", "budget": new_budget}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def get_budget_status(month: Optional[int] = None, year: Optional[int] = None) -> dict:
    """Get the status of all budgets for a specific month and year."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    _, num_days = calendar.monthrange(year, month)
    
    # Calculate days remaining
    if year == today.year and month == today.month:
        days_remaining = num_days - today.day + 1 # Include today
    elif year > today.year or (year == today.year and month > today.month):
        days_remaining = num_days
    else:
        days_remaining = 0
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            cursor.execute('''
                SELECT b.*, c.name as category_name
                FROM budgets b
                LEFT JOIN categories c ON b.category_id = c.id
                WHERE b.month = ? AND b.year = ?
            ''', (month, year))
            
            budgets = [dict(row) for row in cursor.fetchall()]
            
            month_str = f"{year}-{month:02d}"
            
            status_list = []
            overall_budget = None
            
            for b in budgets:
                if b['category_id'] is None:
                    cursor.execute('''
                        SELECT SUM(amount) as spent
                        FROM transactions
                        WHERE type = 'expense' AND strftime('%Y-%m', date) = ?
                    ''', (month_str,))
                    overall_budget = b
                else:
                    cursor.execute('''
                        SELECT SUM(amount) as spent
                        FROM transactions
                        WHERE type = 'expense'
                          AND (category_id = ? OR category_id IN (SELECT id FROM categories WHERE parent_id = ?))
                          AND strftime('%Y-%m', date) = ?
                    ''', (b['category_id'], b['category_id'], month_str))
                    
                spent_row = cursor.fetchone()
                spent = spent_row['spent'] if spent_row and spent_row['spent'] else 0.0
                
                monthly_limit = b['monthly_limit']
                remaining = monthly_limit - spent
                percentage = (spent / monthly_limit) * 100 if monthly_limit > 0 else 0
                
                if percentage < 80:
                    status = 'on_track'
                elif percentage < 100:
                    status = 'warning'
                else:
                    status = 'exceeded'
                    
                daily_remaining = remaining / days_remaining if days_remaining > 0 else 0
                
                status_list.append({
                    'id': b['id'],
                    'category_id': b['category_id'],
                    'category_name': b['category_name'] or 'Overall',
                    'monthly_limit': monthly_limit,
                    'spent': spent,
                    'remaining': remaining,
                    'percentage': percentage,
                    'status': status,
                    'days_remaining': days_remaining,
                    'daily_remaining': daily_remaining
                })
                
            return {"status": "success", "budgets": status_list}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def delete_budget(budget_id: int) -> dict:
    """Delete a budget by ID."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            cursor.execute("DELETE FROM budgets WHERE id = ?", (budget_id,))
            db.commit()
            if cursor.rowcount > 0:
                return {"status": "success", "message": f"Budget {budget_id} deleted"}
            return {"status": "error", "message": "Budget not found"}
    except Exception as e:
        return {"status": "error", "message": str(e)}
