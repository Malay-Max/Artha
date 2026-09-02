from typing import Optional
from datetime import date as datetime_date
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from artha.app import mcp
from artha.db import get_db

@mcp.tool()
def create_recurring(
    description: str,
    amount: float,
    frequency: str,
    next_due: str,
    category_id: Optional[int] = None,
    account_id: Optional[int] = None,
    auto_log: bool = False,
    frequency_days: Optional[int] = None
) -> dict:
    """Create a new recurring payment."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            if frequency == 'custom' and frequency_days is None:
                return {"error": "frequency_days must be provided when frequency is 'custom'"}
                
            cursor.execute(
                """INSERT INTO recurring 
                   (description, amount, frequency, next_due, category_id, account_id, auto_log, frequency_days, is_active) 
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (description, amount, frequency, next_due, category_id, account_id, auto_log, frequency_days, True)
            )
            
            db.commit()
            recurring_id = cursor.lastrowid
            
            cursor.execute("SELECT * FROM recurring WHERE id = ?", (recurring_id,))
            record = dict(cursor.fetchone())
            
            # Convert auto_log and is_active to bool
            record['auto_log'] = bool(record['auto_log'])
            record['is_active'] = bool(record['is_active'])
            
            return {"recurring": record}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def list_recurring() -> dict:
    """Return all recurring payments (active and inactive) with account and category details."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            cursor.execute("""
                SELECT r.*, c.name as category_name, c.icon as category_icon, a.name as account_name
                FROM recurring r
                LEFT JOIN categories c ON r.category_id = c.id
                LEFT JOIN accounts a ON r.account_id = a.id
                ORDER BY r.next_due ASC
            """)
            records = []
            for row in cursor.fetchall():
                d = dict(row)
                d['auto_log'] = bool(d['auto_log'])
                d['is_active'] = bool(d['is_active'])
                records.append(d)
                
            return {"count": len(records), "recurring": records}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def update_recurring(
    recurring_id: int,
    description: Optional[str] = None,
    amount: Optional[float] = None,
    category_id: Optional[int] = None,
    account_id: Optional[int] = None,
    frequency: Optional[str] = None,
    frequency_days: Optional[int] = None,
    next_due: Optional[str] = None,
    auto_log: Optional[bool] = None,
    is_active: Optional[bool] = None
) -> dict:
    """Update a recurring payment."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            updates = []
            params = []
            
            if description is not None:
                updates.append("description = ?")
                params.append(description)
            if amount is not None:
                updates.append("amount = ?")
                params.append(amount)
            if category_id is not None:
                updates.append("category_id = ?")
                params.append(category_id)
            if account_id is not None:
                updates.append("account_id = ?")
                params.append(account_id)
            if frequency is not None:
                updates.append("frequency = ?")
                params.append(frequency)
                if frequency == 'custom' and frequency_days is None:
                    return {"error": "frequency_days must be provided when frequency is 'custom'"}
            if frequency_days is not None:
                updates.append("frequency_days = ?")
                params.append(frequency_days)
            if next_due is not None:
                updates.append("next_due = ?")
                params.append(next_due)
            if auto_log is not None:
                updates.append("auto_log = ?")
                params.append(auto_log)
            if is_active is not None:
                updates.append("is_active = ?")
                params.append(is_active)
                
            if not updates:
                return {"error": "No fields to update."}
                
            params.append(recurring_id)
            
            query = f"UPDATE recurring SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, params)
            db.commit()
            
            cursor.execute("SELECT * FROM recurring WHERE id = ?", (recurring_id,))
            row = cursor.fetchone()
            if not row:
                return {"error": "Recurring payment not found."}
                
            record = dict(row)
            record['auto_log'] = bool(record['auto_log'])
            record['is_active'] = bool(record['is_active'])
            return {"recurring": record}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def delete_recurring(recurring_id: int) -> dict:
    """Delete a recurring payment."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            cursor.execute("DELETE FROM recurring WHERE id = ?", (recurring_id,))
            if cursor.rowcount == 0:
                return {"error": "Recurring payment not found."}
                
            db.commit()
            return {"success": True, "message": f"Recurring payment {recurring_id} deleted."}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def get_upcoming_payments(days_ahead: int = 30) -> dict:
    """Return all active recurring payments where next_due is within the next N days."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            today = datetime_date.today()
            end_date = today + timedelta(days=days_ahead)
            
            cursor.execute(
                """SELECT r.*, c.name as category_name, c.icon as category_icon, a.name as account_name
                   FROM recurring r
                   LEFT JOIN categories c ON r.category_id = c.id
                   LEFT JOIN accounts a ON r.account_id = a.id
                   WHERE r.is_active = 1 AND r.next_due <= ?
                   ORDER BY r.next_due ASC""",
                (end_date.isoformat(),)
            )
            
            payments = []
            for row in cursor.fetchall():
                d = dict(row)
                d['auto_log'] = bool(d['auto_log'])
                d['is_active'] = bool(d['is_active'])
                due_date = datetime.strptime(d['next_due'], "%Y-%m-%d").date()
                days_until = (due_date - today).days
                d['days_until_due'] = days_until
                payments.append(d)
                
            return {"count": len(payments), "upcoming": payments}
    except Exception as e:
        return {"error": str(e)}

@mcp.tool()
def process_recurring() -> dict:
    """Process active recurring payments that are due and have auto_log enabled."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            
            today_iso = datetime_date.today().isoformat()
            
            cursor.execute(
                """SELECT * FROM recurring 
                   WHERE is_active = 1 AND auto_log = 1 AND next_due <= ?""",
                (today_iso,)
            )
            
            processed = []
            rows = cursor.fetchall()
            
            for row in rows:
                r = dict(row)
                due_date = datetime.strptime(r['next_due'], "%Y-%m-%d").date()
                
                # Create transaction
                cursor.execute(
                    """INSERT INTO transactions (type, amount, description, date, category_id, account_id)
                       VALUES (?, ?, ?, ?, ?, ?)""",
                    ("expense", r['amount'], f"{r['description']} (Auto-logged)", r['next_due'], r['category_id'], r['account_id'])
                )
                
                # Update account balance if account_id is provided
                if r['account_id']:
                    cursor.execute(
                        "UPDATE accounts SET balance = balance - ? WHERE id = ?",
                        (r['amount'], r['account_id'])
                    )
                
                # Calculate next due date
                next_due_date = due_date
                if r['frequency'] == 'monthly':
                    next_due_date = due_date + relativedelta(months=1)
                elif r['frequency'] == 'weekly':
                    next_due_date = due_date + timedelta(days=7)
                elif r['frequency'] == 'yearly':
                    next_due_date = due_date + relativedelta(years=1)
                elif r['frequency'] == 'custom':
                    days = r.get('frequency_days') or 0
                    next_due_date = due_date + timedelta(days=days)
                    
                new_next_due = next_due_date.isoformat()
                
                # Update next_due in recurring table
                cursor.execute(
                    "UPDATE recurring SET next_due = ? WHERE id = ?",
                    (new_next_due, r['id'])
                )
                
                processed.append({
                    "recurring_id": r['id'],
                    "amount": r['amount'],
                    "old_next_due": r['next_due'],
                    "new_next_due": new_next_due
                })
                
            db.commit()
            return {"processed_count": len(processed), "processed": processed}
    except Exception as e:
        return {"error": str(e)}
