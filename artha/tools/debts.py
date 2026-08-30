from typing import Optional, Dict
from datetime import date as date_mod
from artha.app import mcp
from artha.db import get_db


@mcp.tool()
def split_bill(
    total_amount: float,
    description: str,
    paid_by: str = "me",
    split_among: list[int] | None = None,
    split_type: str = "equal",
    category_id: int | None = None,
    account_id: int | None = None,
    date: str | None = None,
    custom_amounts: Dict[str, float] | None = None,
) -> dict:
    """Split a bill among multiple people. Use paid_by='me' if you paid, or a person_id if someone else paid. split_type can be 'equal' or 'custom'."""
    try:
        if split_among is None:
            split_among = []

        with get_db() as db:
            cursor = db.cursor()

            tx_date = date if date else date_mod.today().isoformat()

            if account_id is None:
                cursor.execute("SELECT id FROM accounts WHERE is_primary = 1")
                row = cursor.fetchone()
                if row:
                    account_id = row["id"]

            # Validate people exist
            for p_id in split_among:
                cursor.execute("SELECT id FROM people WHERE id = ?", (p_id,))
                if not cursor.fetchone():
                    return {"error": f"Person with ID {p_id} not found."}

            # Calculate splits
            splits = {}

            if split_type == "equal":
                total_people = len(split_among) + 1  # +1 for you
                equal_share = total_amount / total_people
                for p_id in split_among:
                    splits[str(p_id)] = equal_share
                splits["me"] = equal_share

            elif split_type == "custom":
                if not custom_amounts:
                    return {"error": "custom_amounts is required for custom split_type"}
                splits = custom_amounts
            else:
                return {"error": "split_type must be 'equal' or 'custom'"}

            your_share = splits.get("me", 0.0)

            summary = {
                "total_amount": total_amount,
                "description": description,
                "your_share": your_share,
                "splits": [],
            }

            if paid_by == "me":
                # You paid the full bill — deduct total from account, log your share as expense
                if account_id:
                    # Check if this is a credit card (dues go up when you spend)
                    cursor.execute("SELECT type FROM accounts WHERE id = ?", (account_id,))
                    acc_row = cursor.fetchone()
                    is_cc = acc_row and acc_row["type"] == "credit_card"

                    cursor.execute(
                        "INSERT INTO transactions (type, amount, description, date, category_id, account_id) VALUES (?, ?, ?, ?, ?, ?)",
                        ("expense", your_share, description, tx_date, category_id, account_id),
                    )
                    if is_cc:
                        cursor.execute(
                            "UPDATE accounts SET balance = balance + ? WHERE id = ?",
                            (total_amount, account_id),
                        )
                    else:
                        cursor.execute(
                            "UPDATE accounts SET balance = balance - ? WHERE id = ?",
                            (total_amount, account_id),
                        )

                for p_id in split_among:
                    share = splits.get(str(p_id), 0.0)
                    if share > 0:
                        cursor.execute(
                            "INSERT INTO debts (person_id, amount, description, date, type) VALUES (?, ?, ?, ?, ?)",
                            (p_id, share, description, tx_date, "split"),
                        )
                        summary["splits"].append({"person_id": p_id, "owes_you": share})

            else:
                # Someone else paid
                try:
                    payer_id = int(paid_by)
                except ValueError:
                    return {"error": "paid_by must be 'me' or a valid person_id (integer as string)."}

                if your_share > 0:
                    # You owe the payer
                    cursor.execute(
                        "INSERT INTO debts (person_id, amount, description, date, type) VALUES (?, ?, ?, ?, ?)",
                        (payer_id, -your_share, description, tx_date, "split"),
                    )
                    summary["splits"].append({"person_id": payer_id, "you_owe": your_share})

            db.commit()
            return summary
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def list_debts() -> dict:
    """Return net balance with each person. Positive net_amount = they owe you, negative = you owe them."""
    try:
        with get_db() as db:
            cursor = db.cursor()

            cursor.execute("""
                SELECT p.id, p.name,
                       COALESCE(SUM(d.amount), 0) AS net_amount,
                       COUNT(d.id) AS transaction_count
                FROM people p
                LEFT JOIN debts d ON p.id = d.person_id
                GROUP BY p.id
                HAVING transaction_count > 0 OR net_amount != 0
            """)

            people_debts = [dict(row) for row in cursor.fetchall()]

            total_owed_to_you = sum(d["net_amount"] for d in people_debts if d["net_amount"] > 0)
            total_you_owe = sum(-d["net_amount"] for d in people_debts if d["net_amount"] < 0)

            return {
                "debts": people_debts,
                "total_owed_to_you": total_owed_to_you,
                "total_you_owe": total_you_owe,
            }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def get_debt_with(person_id: int) -> dict:
    """Return detailed debt history with one person, including net balance."""
    try:
        with get_db() as db:
            cursor = db.cursor()

            cursor.execute("SELECT name FROM people WHERE id = ?", (person_id,))
            person_row = cursor.fetchone()
            if not person_row:
                return {"error": "Person not found."}

            cursor.execute(
                """
                SELECT id, amount, description, date, type
                FROM debts
                WHERE person_id = ?
                ORDER BY date DESC, id DESC
                """,
                (person_id,),
            )

            history = [dict(row) for row in cursor.fetchall()]

            cursor.execute("SELECT COALESCE(SUM(amount), 0) AS net_balance FROM debts WHERE person_id = ?", (person_id,))
            net_balance = cursor.fetchone()["net_balance"]

            return {
                "person_id": person_id,
                "name": person_row["name"],
                "net_balance": net_balance,
                "history": history,
            }
    except Exception as e:
        return {"error": str(e)}


@mcp.tool()
def settle_debt(
    person_id: int,
    amount: float,
    method: str = "cash",
    notes: str | None = None,
    date: str | None = None,
) -> dict:
    """Record a settlement payment. Amount is always positive. Automatically determines direction based on current net balance."""
    try:
        with get_db() as db:
            cursor = db.cursor()

            tx_date = date if date else date_mod.today().isoformat()

            # Check current net balance
            cursor.execute("SELECT COALESCE(SUM(amount), 0) AS net_balance FROM debts WHERE person_id = ?", (person_id,))
            net_balance = cursor.fetchone()["net_balance"]

            if net_balance == 0:
                return {"error": "No debt to settle."}

            if amount <= 0:
                return {"error": "Amount must be positive."}

            # Determine settlement direction
            if net_balance > 0:
                # They owe you → they paid you back → reduce their debt
                settlement_amount = -amount
            else:
                # You owe them → you paid them → reduce your debt
                settlement_amount = amount

            desc = f"Settlement ({method})"
            if notes:
                desc += f" - {notes}"

            cursor.execute(
                "INSERT INTO debts (person_id, amount, description, date, type) VALUES (?, ?, ?, ?, ?)",
                (person_id, settlement_amount, desc, tx_date, "settlement"),
            )

            db.commit()
            record_id = cursor.lastrowid

            cursor.execute("SELECT * FROM debts WHERE id = ?", (record_id,))
            record = dict(cursor.fetchone())

            # New net balance
            cursor.execute("SELECT COALESCE(SUM(amount), 0) AS net_balance FROM debts WHERE person_id = ?", (person_id,))
            new_net_balance = cursor.fetchone()["net_balance"]

            return {
                "settlement": record,
                "new_net_balance": new_net_balance,
            }
    except Exception as e:
        return {"error": str(e)}
