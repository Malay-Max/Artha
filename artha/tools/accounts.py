import logging
from datetime import datetime
from artha.app import mcp
from artha.db import get_db

logger = logging.getLogger("artha.tools.accounts")


def _clean_account(acc: dict) -> dict:
    """Add computed fields and strip nulls from an account dict."""
    if acc.get('type') == 'credit_card' and acc.get('credit_limit') is not None:
        acc['outstanding_dues'] = acc['balance']
        acc['available_credit'] = acc['credit_limit'] - acc['balance']
    # Strip null fields for cleaner AI output
    return {k: v for k, v in acc.items() if v is not None}


@mcp.tool()
def create_account(
    name: str,
    type: str,
    balance: float = 0.0,
    currency: str = 'INR',
    credit_limit: float | None = None,
    bank_name: str | None = None,
    last_four: str | None = None,
    color: str | None = None,
    is_primary: bool = False
) -> dict:
    """Create a new financial account.

    Type must be one of: bank, credit_card, cash, digital_wallet.
    For credit cards, 'balance' represents outstanding dues (positive = you owe money).
    Set is_primary=True to make this the default account for daily transactions.
    """
    logger.info(f"[TOOL] create_account called: name='{name}', type='{type}', balance={balance}, bank='{bank_name}'")
    if type not in ['bank', 'credit_card', 'cash', 'digital_wallet']:
        logger.warning(f"[TOOL] create_account invalid type: {type}")
        return {"error": f"Invalid account type: {type}. Must be one of: bank, credit_card, cash, digital_wallet"}

    try:
        with get_db() as db:
            if is_primary:
                db.execute("UPDATE accounts SET is_primary = 0")

            now = datetime.now().isoformat()
            cursor = db.execute(
                """
                INSERT INTO accounts (name, type, balance, currency, credit_limit, bank_name, last_four, color, is_primary, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (name, type, balance, currency, credit_limit, bank_name, last_four, color, is_primary, now, now)
            )
            account_id = cursor.lastrowid
            db.commit()

            cursor = db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,))
            account = _clean_account(dict(cursor.fetchone()))
            logger.info(f"[TOOL] create_account SUCCESS: created account id={account_id}, name='{name}'")
            return account
    except Exception as e:
        logger.error(f"[TOOL] create_account ERROR: {e}", exc_info=True)
        return {"error": str(e)}


@mcp.tool()
def list_accounts() -> dict:
    """List all accounts with balances.

    For credit cards, returns 'outstanding_dues' (amount owed) and 'available_credit' (limit minus dues).
    For bank/cash/wallet accounts, 'balance' is the available funds.
    """
    logger.info("[TOOL] list_accounts called")
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM accounts ORDER BY name ASC")
            accounts = [_clean_account(dict(row)) for row in cursor.fetchall()]

            return {
                "total_count": len(accounts),
                "accounts": accounts
            }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def get_account(account_id: int) -> dict:
    """Return a single account by ID with full details."""
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,))
            row = cursor.fetchone()
            if not row:
                return {"error": f"Account with ID {account_id} not found"}

            return _clean_account(dict(row))
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def update_account(
    account_id: int,
    name: str | None = None,
    type: str | None = None,
    balance: float | None = None,
    credit_limit: float | None = None,
    bank_name: str | None = None,
    last_four: str | None = None,
    color: str | None = None,
    is_primary: bool | None = None
) -> dict:
    """Update fields of an existing account. Only provided fields are changed."""
    if type is not None and type not in ['bank', 'credit_card', 'cash', 'digital_wallet']:
        return {"error": f"Invalid account type: {type}"}

    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,))
            if not cursor.fetchone():
                return {"error": f"Account with ID {account_id} not found"}

            if is_primary:
                db.execute("UPDATE accounts SET is_primary = 0")

            fields = []
            values = []
            if name is not None: fields.append("name = ?"); values.append(name)
            if type is not None: fields.append("type = ?"); values.append(type)
            if balance is not None: fields.append("balance = ?"); values.append(balance)
            if credit_limit is not None: fields.append("credit_limit = ?"); values.append(credit_limit)
            if bank_name is not None: fields.append("bank_name = ?"); values.append(bank_name)
            if last_four is not None: fields.append("last_four = ?"); values.append(last_four)
            if color is not None: fields.append("color = ?"); values.append(color)
            if is_primary is not None: fields.append("is_primary = ?"); values.append(is_primary)

            if not fields:
                return {"error": "No fields to update provided."}

            fields.append("updated_at = ?")
            values.append(datetime.now().isoformat())
            values.append(account_id)

            db.execute(f"UPDATE accounts SET {', '.join(fields)} WHERE id = ?", tuple(values))
            db.commit()

            cursor = db.execute("SELECT * FROM accounts WHERE id = ?", (account_id,))
            return _clean_account(dict(cursor.fetchone()))
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def delete_account(account_id: int) -> dict:
    """Delete an account. Fails if the account has any transactions linked to it."""
    try:
        with get_db() as db:
            cursor = db.execute("SELECT COUNT(*) as cnt FROM transactions WHERE account_id = ? OR to_account_id = ?", (account_id, account_id))
            if cursor.fetchone()['cnt'] > 0:
                return {"error": "Cannot delete account that has transactions. Delete or reassign transactions first."}

            cursor = db.execute("DELETE FROM accounts WHERE id = ?", (account_id,))
            if cursor.rowcount == 0:
                return {"error": f"Account with ID {account_id} not found"}

            db.commit()
            return {"success": f"Account {account_id} deleted successfully"}
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def get_net_worth() -> dict:
    """Calculate total net worth.

    Net Worth = sum of all bank/cash/wallet balances MINUS credit card outstanding dues.
    Returns breakdown by account showing assets and liabilities separately.
    """
    try:
        with get_db() as db:
            cursor = db.execute("SELECT * FROM accounts")
            accounts = [dict(row) for row in cursor.fetchall()]

            assets = []
            liabilities = []
            total_assets = 0.0
            total_liabilities = 0.0

            for acc in accounts:
                if acc['type'] == 'credit_card':
                    liabilities.append({
                        "name": acc['name'],
                        "outstanding_dues": acc['balance'],
                        "credit_limit": acc.get('credit_limit'),
                    })
                    total_liabilities += acc['balance']
                else:
                    assets.append({
                        "name": acc['name'],
                        "balance": acc['balance'],
                        "type": acc['type'],
                    })
                    total_assets += acc['balance']

            net_worth = total_assets - total_liabilities

            return {
                "net_worth": round(net_worth, 2),
                "total_assets": round(total_assets, 2),
                "total_liabilities": round(total_liabilities, 2),
                "assets": assets,
                "liabilities": liabilities,
            }
    except Exception as e:
        return {"error": str(e)}
