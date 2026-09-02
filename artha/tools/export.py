import csv
import io
import json
from typing import Optional
from artha.app import mcp
from artha.db import get_db

@mcp.tool()
def export_transactions(date_from: Optional[str] = None, date_to: Optional[str] = None, format: str = 'csv') -> dict:
    """
    Export transactions in CSV or JSON format.
    Filter by date range (optional).
    CSV: return the CSV content as a string with headers: Date, Description, Type, Amount, Category, Account, Tags, Notes
    JSON: return list of transaction dicts
    Include all transaction details with joined category and account names.
    Tags are comma-separated in CSV.
    """
    try:
        with get_db() as db:
            query = """
                SELECT 
                    t.date as Date,
                    t.description as Description,
                    t.type as Type,
                    t.amount as Amount,
                    c.name as Category,
                    a.name as Account,
                    GROUP_CONCAT(tg.name, ', ') as Tags,
                    t.notes as Notes
                FROM transactions t
                LEFT JOIN categories c ON t.category_id = c.id
                LEFT JOIN accounts a ON t.account_id = a.id
                LEFT JOIN transaction_tags tt ON t.id = tt.transaction_id
                LEFT JOIN tags tg ON tt.tag_id = tg.id
                WHERE 1=1
            """
            params = []
            
            if date_from:
                query += " AND t.date >= ?"
                params.append(date_from)
            if date_to:
                query += " AND t.date <= ?"
                params.append(date_to)
                
            query += " GROUP BY t.id ORDER BY t.date DESC, t.id DESC"
            
            cursor = db.execute(query, params)
            rows = cursor.fetchall()
            
            # Convert sqlite3.Row objects to dicts
            data = [dict(row) for row in rows]
            
            if format.lower() == 'csv':
                output = io.StringIO()
                writer = csv.DictWriter(output, fieldnames=["Date", "Description", "Type", "Amount", "Category", "Account", "Tags", "Notes"])
                writer.writeheader()
                if data:
                    writer.writerows(data)
                
                return {
                    "format": "csv",
                    "count": len(data),
                    "data": output.getvalue()
                }
            elif format.lower() == 'json':
                return {
                    "format": "json",
                    "count": len(data),
                    "data": data
                }
            else:
                return {"error": f"Unsupported format: {format}. Use 'csv' or 'json'."}
                
    except Exception as e:
        return {"error": str(e)}
