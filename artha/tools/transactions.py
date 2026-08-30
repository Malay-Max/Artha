import logging
from datetime import date as date_today_mod, datetime
from artha.server import mcp
from artha.db import get_db

logger = logging.getLogger("artha.tools.transactions")


def _handle_tags(db, transaction_id: int, tags: list[str]):
    """Create/link tags for a transaction. Replaces existing tags."""
    db.execute("DELETE FROM transaction_tags WHERE transaction_id = ?", (transaction_id,))
    if not tags:
        return

    for tag_name in tags:
        tag_name = tag_name.strip().lower()
        if not tag_name:
            continue

        cursor = db.execute("SELECT id FROM tags WHERE name = ?", (tag_name,))
        row = cursor.fetchone()
        if row:
            tag_id = row["id"]
        else:
            cursor = db.execute("INSERT INTO tags (name) VALUES (?)", (tag_name,))
            tag_id = cursor.lastrowid

        db.execute(
            "INSERT OR IGNORE INTO transaction_tags (transaction_id, tag_id) VALUES (?, ?)",
            (transaction_id, tag_id),
        )


def _get_transaction_dict(db, transaction_id: int) -> dict:
    """Fetch a single transaction with joined account/category names and tags."""
    cursor = db.execute(
        """
        SELECT t.*, a.name as account_name, c.name as category_name, ta.name as to_account_name
        FROM transactions t
        LEFT JOIN accounts a ON t.account_id = a.id
        LEFT JOIN categories c ON t.category_id = c.id
        LEFT JOIN accounts ta ON t.to_account_id = ta.id
        WHERE t.id = ?
        """,
        (transaction_id,),
    )
    row = cursor.fetchone()
    if not row:
        return {}

    tx = dict(row)
    tag_cursor = db.execute(
        """
        SELECT tg.name
        FROM tags tg
        JOIN transaction_tags tt ON tg.id = tt.tag_id
        WHERE tt.transaction_id = ?
        """,
        (transaction_id,),
    )
    tx["tags"] = [r["name"] for r in tag_cursor.fetchall()]
    return tx


@mcp.tool()
def add_transaction(
    amount: float,
    description: str,
    type: str = "expense",
    category_id: int | None = None,
    account_id: int | None = None,
    date: str | None = None,
    tags: list[str] | None = None,
    notes: str | None = None,
) -> dict:
    """Add a new income or expense transaction. Auto-updates account balance. If no account is specified, uses the primary account. If no date, uses today."""
    logger.info(f"[TOOL] add_transaction called: amount={amount}, type='{type}', desc='{description}', account_id={account_id}")
    if type not in ("income", "expense"):
        logger.warning(f"[TOOL] add_transaction invalid type: {type}")
        return {"error": "Type must be 'income' or 'expense'"}

    try:
        with get_db() as db:
            # Resolve account
            if account_id is None:
                cursor = db.execute("SELECT id FROM accounts WHERE is_primary = 1")
                row = cursor.fetchone()
                if not row:
                    logger.warning("[TOOL] add_transaction: no primary account found")
                    return {"error": "No account specified and no primary account found"}
                account_id = row["id"]

            tx_date = date if date else date_today_mod.today().isoformat()

            cursor = db.execute(
                """
                INSERT INTO transactions (amount, description, type, category_id, account_id, date, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (amount, description, type, category_id, account_id, tx_date, notes),
            )
            tx_id = cursor.lastrowid

            # Update account balance
            if type == "income":
                db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, account_id))
            else:
                db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, account_id))

            if tags:
                _handle_tags(db, tx_id, tags)

            db.commit()
            result = _get_transaction_dict(db, tx_id)
            logger.info(f"[TOOL] add_transaction SUCCESS: created tx id={tx_id}, amount={amount}, new_balance updated")
            return result

    except Exception as e:
        logger.error(f"[TOOL] add_transaction ERROR: {e}", exc_info=True)
        return {"error": str(e)}


@mcp.tool()
def list_transactions(
    date_from: str | None = None,
    date_to: str | None = None,
    category_id: int | None = None,
    account_id: int | None = None,
    type: str | None = None,
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
    tag: str | None = None,
) -> dict:
    """List transactions with optional filtering by date range, category, account, type, keyword search, and tag. Supports pagination."""
    try:
        with get_db() as db:
            query = """
                SELECT t.*, a.name as account_name, c.name as category_name
                FROM transactions t
                LEFT JOIN accounts a ON t.account_id = a.id
                LEFT JOIN categories c ON t.category_id = c.id
            """
            conditions = []
            params = []

            if tag:
                query += " JOIN transaction_tags tt ON t.id = tt.transaction_id JOIN tags tg ON tt.tag_id = tg.id "
                conditions.append("tg.name = ?")
                params.append(tag)

            if date_from:
                conditions.append("t.date >= ?")
                params.append(date_from)
            if date_to:
                conditions.append("t.date <= ?")
                params.append(date_to)
            if category_id is not None:
                conditions.append("t.category_id = ?")
                params.append(category_id)
            if account_id is not None:
                conditions.append("(t.account_id = ? OR t.to_account_id = ?)")
                params.extend([account_id, account_id])
            if type:
                conditions.append("t.type = ?")
                params.append(type)
            if search:
                conditions.append("(t.description LIKE ? OR t.notes LIKE ?)")
                params.extend([f"%{search}%", f"%{search}%"])

            if conditions:
                query += " WHERE " + " AND ".join(conditions)

            # Count total before pagination
            count_query = f"SELECT COUNT(*) as total FROM ({query})"
            cursor = db.execute(count_query, params)
            total_count = cursor.fetchone()["total"]

            query += " ORDER BY t.date DESC, t.id DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor = db.execute(query, params)
            rows = cursor.fetchall()

            transactions = []
            for r in rows:
                tx = dict(r)
                tag_cursor = db.execute(
                    "SELECT tg.name FROM tags tg JOIN transaction_tags tt ON tg.id = tt.tag_id WHERE tt.transaction_id = ?",
                    (tx["id"],),
                )
                tx["tags"] = [tr["name"] for tr in tag_cursor.fetchall()]
                transactions.append(tx)

            return {"total_count": total_count, "transactions": transactions}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def get_transaction(transaction_id: int) -> dict:
    """Return a single transaction by ID, including account name, category name, and tags."""
    try:
        with get_db() as db:
            tx = _get_transaction_dict(db, transaction_id)
            if not tx:
                return {"error": f"Transaction {transaction_id} not found"}
            return tx
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def update_transaction(
    transaction_id: int,
    amount: float | None = None,
    description: str | None = None,
    type: str | None = None,
    category_id: int | None = None,
    account_id: int | None = None,
    date: str | None = None,
    notes: str | None = None,
    tags: list[str] | None = None,
) -> dict:
    """Update fields of an existing transaction. If amount, type, or account changes, account balances are recalculated."""
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,))
            old_tx = cursor.fetchone()
            if not old_tx:
                return {"error": f"Transaction {transaction_id} not found"}
            old_tx = dict(old_tx)

            new_amount = amount if amount is not None else old_tx["amount"]
            new_type = type if type is not None else old_tx["type"]
            new_account_id = account_id if account_id is not None else old_tx["account_id"]

            # Recalculate balances if financial fields changed
            if amount is not None or type is not None or account_id is not None:
                # Reverse old effect
                if old_tx["type"] == "income":
                    db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (old_tx["amount"], old_tx["account_id"]))
                elif old_tx["type"] == "expense":
                    db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (old_tx["amount"], old_tx["account_id"]))
                elif old_tx["type"] == "transfer":
                    db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (old_tx["amount"], old_tx["account_id"]))
                    if old_tx["to_account_id"]:
                        db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (old_tx["amount"], old_tx["to_account_id"]))

                # Apply new effect
                if new_type == "income":
                    db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (new_amount, new_account_id))
                elif new_type == "expense":
                    db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (new_amount, new_account_id))
                elif new_type == "transfer":
                    db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (new_amount, new_account_id))
                    if old_tx["to_account_id"]:
                        db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (new_amount, old_tx["to_account_id"]))

            # Build UPDATE query
            fields = []
            values = []
            if amount is not None: fields.append("amount = ?"); values.append(amount)
            if description is not None: fields.append("description = ?"); values.append(description)
            if type is not None: fields.append("type = ?"); values.append(type)
            if category_id is not None: fields.append("category_id = ?"); values.append(category_id)
            if account_id is not None: fields.append("account_id = ?"); values.append(account_id)
            if date is not None: fields.append("date = ?"); values.append(date)
            if notes is not None: fields.append("notes = ?"); values.append(notes)

            if fields:
                values.append(transaction_id)
                db.execute(f"UPDATE transactions SET {', '.join(fields)} WHERE id = ?", tuple(values))

            if tags is not None:
                _handle_tags(db, transaction_id, tags)

            db.commit()
            return _get_transaction_dict(db, transaction_id)
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def delete_transaction(transaction_id: int) -> dict:
    """Delete a transaction and reverse its balance effects on the associated account."""
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,))
            tx = cursor.fetchone()
            if not tx:
                return {"error": f"Transaction {transaction_id} not found"}
            tx = dict(tx)

            # Reverse balance effect
            if tx["type"] == "income":
                db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (tx["amount"], tx["account_id"]))
            elif tx["type"] == "expense":
                db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (tx["amount"], tx["account_id"]))
            elif tx["type"] == "transfer":
                db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (tx["amount"], tx["account_id"]))
                if tx["to_account_id"]:
                    db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (tx["amount"], tx["to_account_id"]))

            db.execute("DELETE FROM transaction_tags WHERE transaction_id = ?", (transaction_id,))
            db.execute("DELETE FROM transactions WHERE id = ?", (transaction_id,))
            db.commit()

            return {"success": f"Transaction {transaction_id} deleted successfully"}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def transfer(
    from_account_id: int,
    to_account_id: int,
    amount: float,
    description: str = "Transfer",
    date: str | None = None,
) -> dict:
    """Create a transfer transaction between two accounts. Subtracts from source, adds to destination."""
    try:
        with get_db() as db:
            tx_date = date if date else date_today_mod.today().isoformat()

            cursor = db.execute(
                """
                INSERT INTO transactions (amount, description, type, account_id, to_account_id, date)
                VALUES (?, ?, 'transfer', ?, ?, ?)
                """,
                (amount, description, from_account_id, to_account_id, tx_date),
            )
            tx_id = cursor.lastrowid

            db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, from_account_id))
            db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, to_account_id))

            db.commit()
            return _get_transaction_dict(db, tx_id)
    except Exception as e:
        return {"error": str(e)}
