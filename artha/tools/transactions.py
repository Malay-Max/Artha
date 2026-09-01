import logging
from datetime import date as date_today_mod, datetime
from artha.app import mcp
from artha.db import get_db

logger = logging.getLogger("artha.tools.transactions")


def _is_credit_card(db, account_id: int) -> bool:
    """Check if an account is a credit card."""
    cursor = db.execute("SELECT type FROM accounts WHERE id = ?", (account_id,))
    row = cursor.fetchone()
    return row is not None and row["type"] == "credit_card"


def _adjust_balance_for_expense(db, account_id: int, amount: float):
    """Debit an account for an expense. CC: balance goes UP (dues increase). Others: balance goes DOWN."""
    if _is_credit_card(db, account_id):
        db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, account_id))
    else:
        db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, account_id))


def _adjust_balance_for_income(db, account_id: int, amount: float):
    """Credit an account for income. CC: balance goes DOWN (dues decrease). Others: balance goes UP."""
    if _is_credit_card(db, account_id):
        db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, account_id))
    else:
        db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, account_id))


def _reverse_balance_effect(db, tx: dict):
    """Reverse the balance effect of a transaction (for updates and deletes)."""
    if tx["type"] == "income":
        # Reverse income: undo the credit
        if _is_credit_card(db, tx["account_id"]):
            db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (tx["amount"], tx["account_id"]))
        else:
            db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (tx["amount"], tx["account_id"]))
    elif tx["type"] == "expense":
        # Reverse expense: undo the debit
        if _is_credit_card(db, tx["account_id"]):
            db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (tx["amount"], tx["account_id"]))
        else:
            db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (tx["amount"], tx["account_id"]))
    elif tx["type"] == "transfer":
        # Reverse transfer: credit source back, debit destination back (CC-aware)
        if _is_credit_card(db, tx["account_id"]):
            db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (tx["amount"], tx["account_id"]))
        else:
            db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (tx["amount"], tx["account_id"]))

        if tx.get("to_account_id"):
            if _is_credit_card(db, tx["to_account_id"]):
                db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (tx["amount"], tx["to_account_id"]))
            else:
                db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (tx["amount"], tx["to_account_id"]))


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


def _clean_tx(tx: dict) -> dict:
    """Strip null/internal fields from a transaction dict for cleaner output."""
    skip_if_null = {'to_account_id', 'to_account_name', 'notes', 'import_hash', 'category_id', 'category_name'}
    skip_always = {'import_hash'}
    result = {}
    for k, v in tx.items():
        if k in skip_always:
            continue
        if k in skip_if_null and v is None:
            continue
        result[k] = v
    return result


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
    return _clean_tx(tx)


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
    """Log an income or expense transaction.

    Automatically updates account balance (handles credit cards correctly — expenses increase dues, income/payments decrease dues).
    Uses primary account if none specified. Uses today's date if none given.
    """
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
                    return {"error": "No account specified and no primary account found. Create an account first or specify account_id."}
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

            # Update account balance (CC-aware)
            if type == "income":
                _adjust_balance_for_income(db, account_id, amount)
            else:
                _adjust_balance_for_expense(db, account_id, amount)

            if tags:
                _handle_tags(db, tx_id, tags)

            db.commit()
            result = _get_transaction_dict(db, tx_id)
            logger.info(f"[TOOL] add_transaction SUCCESS: created tx id={tx_id}, amount={amount}")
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
    limit: int = 10,
    offset: int = 0,
    search: str | None = None,
    tag: str | None = None,
) -> dict:
    """List transactions with optional filters. Returns paginated results (default 10 per page).

    Use offset for pagination (e.g. offset=10 for page 2). Response includes total_count and has_more to support 'show more' flows.
    Filters: date_from/date_to (YYYY-MM-DD), category_id, account_id, type (income/expense/transfer), search (keyword), tag.
    """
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
                transactions.append(_clean_tx(tx))

            return {
                "total_count": total_count,
                "showing": len(transactions),
                "offset": offset,
                "has_more": (offset + limit) < total_count,
                "transactions": transactions,
            }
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
    """Update fields of an existing transaction. Automatically recalculates account balances if amount, type, or account changes."""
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
                # Reverse old effect (CC-aware)
                _reverse_balance_effect(db, old_tx)

                # Apply new effect (CC-aware)
                if new_type == "income":
                    _adjust_balance_for_income(db, new_account_id, new_amount)
                elif new_type == "expense":
                    _adjust_balance_for_expense(db, new_account_id, new_amount)
                elif new_type == "transfer":
                    dest_acc = old_tx.get("to_account_id")
                    if _is_credit_card(db, new_account_id):
                        db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (new_amount, new_account_id))
                    else:
                        db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (new_amount, new_account_id))

                    if dest_acc:
                        if _is_credit_card(db, dest_acc):
                            db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (new_amount, dest_acc))
                        else:
                            db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (new_amount, dest_acc))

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
    """Delete a transaction and reverse its balance effect on the associated account."""
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM transactions WHERE id = ?", (transaction_id,))
            tx = cursor.fetchone()
            if not tx:
                return {"error": f"Transaction {transaction_id} not found"}
            tx = dict(tx)

            # Reverse balance effect (CC-aware)
            _reverse_balance_effect(db, tx)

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
    """Transfer money between two accounts.

    Handles credit cards correctly:
    - Transfer FROM a CC (e.g. cash advance): CC dues increase
    - Transfer TO a CC (e.g. paying bill): CC dues decrease
    - Transfer between bank accounts: source decreases, destination increases
    """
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

            # Debit source (CC: dues go up; bank: balance goes down)
            if _is_credit_card(db, from_account_id):
                db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, from_account_id))
            else:
                db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, from_account_id))

            # Credit destination (CC: dues go down; bank: balance goes up)
            if _is_credit_card(db, to_account_id):
                db.execute("UPDATE accounts SET balance = balance - ? WHERE id = ?", (amount, to_account_id))
            else:
                db.execute("UPDATE accounts SET balance = balance + ? WHERE id = ?", (amount, to_account_id))

            db.commit()
            return _get_transaction_dict(db, tx_id)
    except Exception as e:
        return {"error": str(e)}
