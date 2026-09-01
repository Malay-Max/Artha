from datetime import date, datetime, timedelta
import calendar
from typing import Optional
from artha.app import mcp
from artha.db import get_db

@mcp.tool()
def get_summary(month: Optional[int] = None, year: Optional[int] = None) -> dict:
    """Get a financial summary for a specific month and year."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            month_str = f"{year}-{month:02d}"
            
            # Current month
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = 'income' AND strftime('%Y-%m', date) = ?", (month_str,))
            total_income = cursor.fetchone()['total'] or 0.0
            
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = 'expense' AND strftime('%Y-%m', date) = ?", (month_str,))
            total_expenses = cursor.fetchone()['total'] or 0.0
            
            cursor.execute("SELECT COUNT(id) as count FROM transactions WHERE strftime('%Y-%m', date) = ?", (month_str,))
            transaction_count = cursor.fetchone()['count'] or 0
            
            savings = total_income - total_expenses
            savings_rate = (savings / total_income * 100) if total_income > 0 else 0
            
            # Previous month
            prev_month = month - 1 if month > 1 else 12
            prev_year = year if month > 1 else year - 1
            prev_month_str = f"{prev_year}-{prev_month:02d}"
            
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = 'income' AND strftime('%Y-%m', date) = ?", (prev_month_str,))
            prev_income = cursor.fetchone()['total'] or 0.0
            
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = 'expense' AND strftime('%Y-%m', date) = ?", (prev_month_str,))
            prev_expenses = cursor.fetchone()['total'] or 0.0
            
            income_change = total_income - prev_income
            income_change_pct = (income_change / prev_income * 100) if prev_income > 0 else 0
            
            expense_change = total_expenses - prev_expenses
            expense_change_pct = (expense_change / prev_expenses * 100) if prev_expenses > 0 else 0
            
            return {
                "status": "success",
                "summary": {
                    "total_income": total_income,
                    "total_expenses": total_expenses,
                    "savings": savings,
                    "savings_rate": savings_rate,
                    "transaction_count": transaction_count,
                    "comparison_previous_month": {
                        "income_change": income_change,
                        "income_change_pct": income_change_pct,
                        "expense_change": expense_change,
                        "expense_change_pct": expense_change_pct
                    }
                }
            }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def get_category_breakdown(month: Optional[int] = None, year: Optional[int] = None, type: str = 'expense') -> dict:
    """Get a category breakdown of transactions for a specific month and year."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            month_str = f"{year}-{month:02d}"
            
            # Get total for percentage calculation
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = ? AND strftime('%Y-%m', date) = ?", (type, month_str))
            total_amount = cursor.fetchone()['total'] or 0.0
            
            if total_amount == 0:
                return {"status": "success", "breakdown": []}
                
            # Get transactions with categories
            cursor.execute('''
                SELECT t.amount, c.id, c.name, c.parent_id, 
                       (SELECT name FROM categories WHERE id = c.parent_id) as parent_name
                FROM transactions t
                LEFT JOIN categories c ON t.category_id = c.id
                WHERE t.type = ? AND strftime('%Y-%m', t.date) = ?
            ''', (type, month_str))
            
            transactions = cursor.fetchall()
            
            # Group by top-level category
            breakdown = {}
            
            for t in transactions:
                cat_id = t['id']
                cat_name = t['name'] or 'Uncategorized'
                parent_id = t['parent_id']
                parent_name = t['parent_name']
                
                top_id = parent_id if parent_id else cat_id
                top_name = parent_name if parent_name else cat_name
                
                if top_name not in breakdown:
                    breakdown[top_name] = {
                        'amount': 0.0,
                        'count': 0,
                        'subcategories': {}
                    }
                    
                breakdown[top_name]['amount'] += t['amount']
                breakdown[top_name]['count'] += 1
                
                if parent_id:
                    sub = cat_name
                    if sub not in breakdown[top_name]['subcategories']:
                        breakdown[top_name]['subcategories'][sub] = {'amount': 0.0, 'count': 0}
                    breakdown[top_name]['subcategories'][sub]['amount'] += t['amount']
                    breakdown[top_name]['subcategories'][sub]['count'] += 1
                    
            # Format result
            result = []
            for name, data in breakdown.items():
                subs = []
                for sub_name, sub_data in data['subcategories'].items():
                    subs.append({
                        'name': sub_name,
                        'amount': sub_data['amount'],
                        'count': sub_data['count'],
                        'percentage': (sub_data['amount'] / data['amount'] * 100) if data['amount'] > 0 else 0
                    })
                
                # Sort subcategories by amount
                subs.sort(key=lambda x: x['amount'], reverse=True)
                    
                result.append({
                    'name': name,
                    'amount': data['amount'],
                    'count': data['count'],
                    'percentage': (data['amount'] / total_amount * 100),
                    'subcategories': subs
                })
                
            # Sort by amount
            result.sort(key=lambda x: x['amount'], reverse=True)
            
            return {"status": "success", "breakdown": result}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def get_trends(months: int = 6) -> dict:
    """Get month-by-month financial trends for the last N months."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            today = date.today()
            trends = []
            
            prev_income = None
            prev_expense = None
            
            # Calculate from oldest to newest to determine trends easily
            for i in range(months - 1, -1, -1):
                target_year = today.year + (today.month - i - 1) // 12
                target_month = (today.month - i - 1) % 12 + 1
                
                month_str = f"{target_year}-{target_month:02d}"
                
                cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = 'income' AND strftime('%Y-%m', date) = ?", (month_str,))
                income = cursor.fetchone()['total'] or 0.0
                
                cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE type = 'expense' AND strftime('%Y-%m', date) = ?", (month_str,))
                expense = cursor.fetchone()['total'] or 0.0
                
                savings = income - expense
                savings_rate = (savings / income * 100) if income > 0 else 0
                
                income_trend = 'stable'
                if prev_income is not None:
                    if income > prev_income * 1.05: income_trend = 'increasing'
                    elif income < prev_income * 0.95: income_trend = 'decreasing'
                    
                expense_trend = 'stable'
                if prev_expense is not None:
                    if expense > prev_expense * 1.05: expense_trend = 'increasing'
                    elif expense < prev_expense * 0.95: expense_trend = 'decreasing'
                    
                trends.append({
                    'month': month_str,
                    'income': income,
                    'expense': expense,
                    'savings': savings,
                    'savings_rate': savings_rate,
                    'income_trend': income_trend,
                    'expense_trend': expense_trend
                })
                
                prev_income = income
                prev_expense = expense
                
            # Reverse to have newest first
            trends.reverse()
            
            return {"status": "success", "trends": trends}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def get_top_expenses(month: Optional[int] = None, year: Optional[int] = None, limit: int = 10) -> dict:
    """Get the top largest expense transactions for a specific month and year."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            month_str = f"{year}-{month:02d}"
            
            cursor.execute('''
                SELECT t.id, t.description, t.amount, t.date,
                       c.name as category_name, a.name as account_name
                FROM transactions t
                LEFT JOIN categories c ON t.category_id = c.id
                LEFT JOIN accounts a ON t.account_id = a.id
                WHERE t.type = 'expense' AND strftime('%Y-%m', t.date) = ?
                ORDER BY t.amount DESC
                LIMIT ?
            ''', (month_str, limit))
            
            expenses = [dict(row) for row in cursor.fetchall()]
            
            return {"status": "success", "top_expenses": expenses}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def get_daily_average(month: Optional[int] = None, year: Optional[int] = None) -> dict:
    """Calculate average daily spend and day-by-day breakdown."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            month_str = f"{year}-{month:02d}"
            
            cursor.execute('''
                SELECT date, SUM(amount) as daily_total
                FROM transactions
                WHERE type = 'expense' AND strftime('%Y-%m', date) = ?
                GROUP BY date
                ORDER BY date
            ''', (month_str,))
            
            daily_spends = cursor.fetchall()
            
            days_in_month = calendar.monthrange(year, month)[1]
            
            # Calculate if current month
            days_passed = today.day if (year == today.year and month == today.month) else days_in_month
            
            total_spend = 0
            weekday_spend = 0
            weekend_spend = 0
            weekday_count = 0
            weekend_count = 0
            
            day_by_day = {}
            for row in daily_spends:
                d = row['date']
                amount = row['daily_total']
                day_by_day[d] = amount
                total_spend += amount
                
                dt = datetime.strptime(d, '%Y-%m-%d')
                if dt.weekday() < 5:
                    weekday_spend += amount
                    weekday_count += 1
                else:
                    weekend_spend += amount
                    weekend_count += 1
                    
            total_weekdays_passed = 0
            total_weekends_passed = 0
            
            for d in range(1, days_passed + 1):
                dt = date(year, month, d)
                if dt.weekday() < 5:
                    total_weekdays_passed += 1
                else:
                    total_weekends_passed += 1
            
            avg_daily = total_spend / days_passed if days_passed > 0 else 0
            avg_weekday = weekday_spend / total_weekdays_passed if total_weekdays_passed > 0 else 0
            avg_weekend = weekend_spend / total_weekends_passed if total_weekends_passed > 0 else 0
            
            return {
                "status": "success",
                "average_daily_spend": avg_daily,
                "average_weekday_spend": avg_weekday,
                "average_weekend_spend": avg_weekend,
                "day_by_day": day_by_day
            }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@mcp.tool()
def get_account_summary(account_id: int, month: Optional[int] = None, year: Optional[int] = None) -> dict:
    """Get a summary of transactions for a specific account."""
    today = date.today()
    if month is None:
        month = today.month
    if year is None:
        year = today.year
        
    try:
        with get_db() as db:
            cursor = db.cursor()
            month_str = f"{year}-{month:02d}"
            
            # Basic summary
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE account_id = ? AND type = 'income' AND strftime('%Y-%m', date) = ?", (account_id, month_str))
            total_income = cursor.fetchone()['total'] or 0.0
            
            cursor.execute("SELECT SUM(amount) as total FROM transactions WHERE account_id = ? AND type = 'expense' AND strftime('%Y-%m', date) = ?", (account_id, month_str))
            total_expenses = cursor.fetchone()['total'] or 0.0
            
            cursor.execute("SELECT COUNT(id) as count FROM transactions WHERE account_id = ? AND strftime('%Y-%m', date) = ?", (account_id, month_str))
            transaction_count = cursor.fetchone()['count'] or 0
            
            net_change = total_income - total_expenses
            
            # Top categories
            cursor.execute('''
                SELECT c.name, SUM(t.amount) as total
                FROM transactions t
                LEFT JOIN categories c ON t.category_id = c.id
                WHERE t.account_id = ? AND t.type = 'expense' AND strftime('%Y-%m', t.date) = ?
                GROUP BY c.id
                ORDER BY total DESC
                LIMIT 5
            ''', (account_id, month_str))
            
            top_categories = [{'name': row['name'] or 'Uncategorized', 'amount': row['total']} for row in cursor.fetchall()]
            
            return {
                "status": "success",
                "account_id": account_id,
                "summary": {
                    "total_income": total_income,
                    "total_expenses": total_expenses,
                    "net_change": net_change,
                    "transaction_count": transaction_count,
                    "top_categories": top_categories
                }
            }
    except Exception as e:
        return {"status": "error", "message": str(e)}


@mcp.tool()
def get_account_ledger(account_id: int, limit: int = 50) -> dict:
    """Get a chronological ledger for an account with exact running balance after each transaction."""
    try:
        with get_db() as db:
            cursor = db.cursor()
            cursor.execute("SELECT * FROM accounts WHERE id = ?", (account_id,))
            acc_row = cursor.fetchone()
            if not acc_row:
                return {"error": f"Account {account_id} not found"}

            acc = dict(acc_row)
            is_cc = acc["type"] == "credit_card"
            current_balance = acc["balance"]

            # Fetch all transactions involving this account in chronological order
            cursor.execute(
                """
                SELECT t.*, a.name as account_name, c.name as category_name, ta.name as to_account_name
                FROM transactions t
                LEFT JOIN accounts a ON t.account_id = a.id
                LEFT JOIN categories c ON t.category_id = c.id
                LEFT JOIN accounts ta ON t.to_account_id = ta.id
                WHERE t.account_id = ? OR t.to_account_id = ?
                ORDER BY t.date ASC, t.id ASC
                """,
                (account_id, account_id),
            )
            rows = cursor.fetchall()

            # Reconstruct ledger
            # Work backwards from current_balance to find opening balance or work forward
            # Net effect of all transactions:
            net_delta = 0.0
            tx_effects = []
            for r in rows:
                t = dict(r)
                effect = 0.0
                if t["type"] == "expense":
                    effect = t["amount"] if is_cc else -t["amount"]
                elif t["type"] == "income":
                    effect = -t["amount"] if is_cc else t["amount"]
                elif t["type"] == "transfer":
                    if t["account_id"] == account_id:
                        # Outflow
                        effect = t["amount"] if is_cc else -t["amount"]
                    else:
                        # Inflow
                        effect = -t["amount"] if is_cc else t["amount"]

                tx_effects.append((t, effect))
                net_delta += effect

            # Starting baseline before recorded transactions
            running = current_balance - net_delta

            ledger = []
            for t, effect in tx_effects:
                running += effect
                entry = {
                    "id": t["id"],
                    "date": t["date"],
                    "description": t["description"],
                    "type": t["type"],
                    "amount": t["amount"],
                    "category": t["category_name"] or "Transfer" if t["type"] == "transfer" else (t["category_name"] or "Uncategorized"),
                    "balance_after": round(running, 2),
                }
                if t["type"] == "transfer":
                    if t["account_id"] == account_id:
                        entry["transfer_to"] = t["to_account_name"]
                    else:
                        entry["transfer_from"] = t["account_name"]
                ledger.append(entry)

            # Limit to most recent N if limit provided
            if limit and len(ledger) > limit:
                ledger = ledger[-limit:]

            return {
                "account_id": account_id,
                "account_name": acc["name"],
                "account_type": acc["type"],
                "current_balance": current_balance,
                "ledger_count": len(ledger),
                "ledger": ledger,
            }
    except Exception as e:
        return {"error": str(e)}

