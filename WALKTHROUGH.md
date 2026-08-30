# Artha 💰 — Master Walkthrough & Wise Usage Guide

> **अर्थ** — *Wealth, Meaning, Purpose*

Artha is your private, self-hosted AI-native personal finance engine. Because it runs as an MCP server connected to your Telegram AI bot, you manage your money through **natural conversations** rather than rigid forms or manual spreadsheets.

---

## 🧭 The Artha Philosophy: 5 Rules to Manage Money Wisely

1. **Log In Real Time (Zero Friction)**: Send a quick message in Telegram right after you tap to pay on UPI or card (*"Paid ₹120 for chai and snacks"*). Real-time logging eliminates the painful "where did my salary go?" month-end mystery.
2. **Treat Credit Cards as Liabilities**: Credit card balances in Artha are negative balances representing dues. Never treat credit limit as available wealth.
3. **Use Tags for Cross-Cutting Context**: Categories define *what* you bought (e.g. `Food`, `Fuel`); Tags define *the context* (e.g. `#goa-trip`, `#reimbursable`, `#tax-saving`).
4. **Split Instantly**: Don't let shared dinner or cab bills slip away. Split immediately via Telegram so you always know your exact net debt position.
5. **Review Weekly & Monthly**: Use `get_budget_status` and `get_summary` at the start of each week to calibrate your daily burn rate.

---

## 📚 Complete Tool Reference (41 Tools across 10 Modules)

```mermaid
graph TD
    User([Telegram User]) <--> OpenClaw[OpenClaw AI Gateway]
    OpenClaw <--> Artha[Artha MCP Server]
    Artha --> Acc[1. Accounts & Net Worth]
    Artha --> Tx[2. Transactions & Transfers]
    Artha --> Cat[3. Categories & Hierarchy]
    Artha --> Tag[4. Tags]
    Artha --> Bud[5. Budgets & Burn Rate]
    Artha --> Rep[6. Reports & Analytics]
    Artha --> Soc[7. People & Debts]
    Artha --> Rec[8. Recurring & Subscriptions]
    Artha --> Exp[9. Data Export]
```

---

### Module 1: 🏦 Accounts & Net Worth (6 Tools)

Track all your financial repositories: Savings accounts, Credit Cards, Cash in hand, and Digital Wallets (GPay, Paytm, PhonePe).

| Tool | Parameters | Description |
|:---|:---|:---|
| `create_account` | `name`, `type` (`bank\|credit_card\|cash\|digital_wallet`), `balance`, `credit_limit`, `bank_name`, `last_four`, `is_primary` | Creates a new account. Setting `is_primary=True` marks it as the default for daily expenses. |
| `list_accounts` | *none* | Lists all accounts, current balances, and available credit limits for credit cards. |
| `get_account` | `account_id` | Retrieves detailed information for a specific account. |
| `update_account` | `account_id`, fields to update | Updates name, balance, credit limit, or primary status. |
| `delete_account` | `account_id` | Deletes an account (safe check: prevents deletion if transactions exist). |
| `get_net_worth` | *none* | Calculates total Net Worth: $\sum (\text{Assets}) - \sum (\text{Credit Card Dues})$. |

#### 💬 How to use via Telegram:
- *"Add my SBI Savings account with ₹45,000 balance"*
- *"Add ICICI Amazon Pay Credit Card with ₹1,50,000 limit and current dues of ₹8,400"*
- *"What is my total net worth right now?"*

---

### Module 2: 💸 Transactions & Transfers (6 Tools)

The core engine that records every rupee entering or leaving your financial universe.

| Tool | Parameters | Description |
|:---|:---|:---|
| `add_transaction` | `amount`, `description`, `type` (`expense\|income`), `category_id`, `account_id`, `date`, `tags`, `notes` | Logs an income or expense. Automatically credits or debits the associated account balance. |
| `list_transactions` | `date_from`, `date_to`, `category_id`, `account_id`, `type`, `limit`, `offset`, `search`, `tag` | Powerful filter & search tool with multi-tag filtering, keyword matching, and pagination. |
| `get_transaction` | `transaction_id` | Fetches full metadata and tags for a transaction. |
| `update_transaction` | `transaction_id`, fields to change | Modifies amounts, dates, or categories, automatically adjusting account balances if amounts or accounts change. |
| `delete_transaction` | `transaction_id` | Reverses the financial impact on account balance and removes transaction & tag links. |
| `transfer` | `from_account_id`, `to_account_id`, `amount`, `description`, `date` | Moves money between your own accounts (e.g. paying CC bill or ATM cash withdrawal). |

#### 💬 How to use via Telegram:
- *"Spent ₹480 on Swiggy for dinner"*
- *"Received ₹85,000 August salary in HDFC"*
- *"Transferred ₹10,000 from HDFC to Cash Wallet"*
- *"Show all food transactions from this week"*

---

### Module 3: 🏷️ Categories & Hierarchy (4 Tools)

Pre-loaded with Indian expenditure hierarchies (Food, Housing, Utilities, SIPs, EMIs, Entertainment, etc.).

| Tool | Parameters | Description |
|:---|:---|:---|
| `list_categories` | `type` (`income\|expense`) | Returns full hierarchical tree (Parent $\rightarrow$ Children). |
| `create_category` | `name`, `type`, `parent_id`, `icon` | Creates a new parent or nested sub-category. |
| `update_category` | `category_id`, `name`, `icon` | Modifies category name or emoji icon. |
| `delete_category` | `category_id` | Removes category (safe check: fails if transactions or children exist). |

#### 💬 How to use via Telegram:
- *"Show all expense categories"*
- *"Create a subcategory called 'Pet Care' under Miscellaneous"*

---

### Module 4: 🔖 Tags (3 Tools)

Tags are flexible cross-cutting labels that span across different categories.

| Tool | Parameters | Description |
|:---|:---|:---|
| `list_tags` | *none* | Lists all tags with transaction usage counts. |
| `create_tag` | `name` | Creates a clean, lowercase tag. |
| `delete_tag` | `tag_id` | Removes tag and unlinks it from transactions. |

#### 💡 Best Practice Tagging Patterns:
- **Trip Tracking**: Tag all transport, food, hotels with `#trip-goa` or `#ladakh-2026`.
- **Office Reimbursements**: Tag corporate expenses with `#reimbursable`.
- **Tax Planning**: Tag Section 80C/80D expenses with `#tax-deductible`.

---

### Module 5: 📊 Budgets & Burn Rate (3 Tools)

Set spending boundaries and avoid end-of-month financial crunches.

| Tool | Parameters | Description |
|:---|:---|:---|
| `set_budget` | `monthly_limit`, `category_id` (null = overall), `month`, `year` | Sets or updates a monthly ceiling. |
| `get_budget_status` | `month`, `year` | Calculates: spent so far, remaining amount, % used, health status (`on_track`, `warning`, `exceeded`), and remaining daily spending allowance. |
| `delete_budget` | `budget_id` | Deletes a budget. |

#### 💬 How to use via Telegram:
- *"Set a ₹10,000 monthly budget for Food"*
- *"Set an overall monthly spending limit of ₹45,000"*
- *"How is my budget looking for this month?"*

---

### Module 6: 🤝 Split Bills & Debts (4 Tools)

A complete self-hosted Splitwise killer for friends, roommates, and travel groups.

| Tool | Parameters | Description |
|:---|:---|:---|
| `split_bill` | `total_amount`, `description`, `paid_by` (`'me'` or `person_id`), `split_among`, `split_type`, `custom_amounts` | Splits a bill. Automatically logs your personal share as an expense and records debts for everyone else. |
| `list_debts` | *none* | Returns who owes you money and whom you owe, with total net debt balance. |
| `get_debt_with` | `person_id` | Returns complete ledger history with a specific person. |
| `settle_debt` | `person_id`, `amount`, `method`, `notes`, `date` | Records a settlement payment (UPI/Cash) that reduces debt balance toward zero. |

#### 💬 How to use via Telegram:
- *"Split last night's ₹2,700 BBQ Nation bill between me, Rahul, and Priya"*
- *"Who owes me money right now?"*
- *"Rahul paid me back ₹900 via PhonePe"*
- *"Show my complete transaction history with Rahul"*

---

### Module 7: 👥 People Registry (2 Tools)

| Tool | Parameters | Description |
|:---|:---|:---|
| `create_person` | `name`, `phone`, `notes` | Adds a friend, roommate, or colleague. |
| `list_people` | *none* | Lists all registered people along with their net debt balances. |

---

### Module 8: 🔄 Recurring Payments & Subscriptions (6 Tools)

Never miss an electricity bill, credit card due date, SIP debit, or OTT renewal.

| Tool | Parameters | Description |
|:---|:---|:---|
| `create_recurring` | `description`, `amount`, `frequency` (`monthly\|weekly\|yearly\|custom`), `next_due`, `category_id`, `account_id`, `auto_log`, `frequency_days` | Creates a subscription or recurring expense with optional auto-logging. |
| `list_recurring` | *none* | Lists all active and inactive recurring payments. |
| `update_recurring` | `recurring_id`, fields to change | Modifies amounts, dates, or active status. |
| `delete_recurring` | `recurring_id` | Removes a recurring payment. |
| `get_upcoming_payments` | `days_ahead` (default: 7) | Checks what bills and debits are due in the next $N$ days. |
| `process_recurring` | *none* | Auto-logs all due recurring transactions and advances next due dates. |

#### 💬 How to use via Telegram:
- *"Add a recurring ₹649 Netflix subscription due on 1st of every month from ICICI card with auto-log"*
- *"Add SIP of ₹5,000 on the 5th of every month"*
- *"What bills are coming up in the next 10 days?"*

---

### Module 9: 📈 Reports & Analytics (6 Tools)

Transform raw transaction records into actionable wealth insights.

| Tool | Parameters | Description |
|:---|:---|:---|
| `get_summary` | `month`, `year` | Total income, total expenses, net savings, savings rate (%), and MoM comparison. |
| `get_category_breakdown` | `month`, `year`, `type` | Hierarchical breakdown of where money went with percentages. |
| `get_trends` | `months` (default: 6) | 6-month historical trend of income vs expense vs savings rate. |
| `get_top_expenses` | `month`, `year`, `limit` | Identifies largest individual money leaks in a period. |
| `get_daily_average` | `month`, `year` | Daily burn rate, day-by-day graph, weekday vs weekend spending comparison. |
| `get_account_summary` | `account_id`, `month`, `year` | Account-level cashflow and top spending categories. |

#### 💬 How to use via Telegram:
- *"Give me my financial summary for this month"*
- *"Where did I spend the most money this month?"*
- *"Compare my spending on weekdays vs weekends"*
- *"Show my 6-month savings trend"*

---

### Module 10: 📤 Data Export (1 Tool)

| Tool | Parameters | Description |
|:---|:---|:---|
| `export_transactions` | `date_from`, `date_to`, `format` (`csv\|json`) | Exports all transactions with accounts, categories, and tags. |

#### 💬 How to use via Telegram:
- *"Export all my 2026 transactions as CSV"*

---

## 🗓️ Recommended Step-by-Step Setup in Telegram

### Step 1: Initialize Your Accounts (Day 1)
```
You: "Create an HDFC Savings account with ₹75,000 balance and mark it primary"
You: "Create an ICICI Credit Card with ₹1,00,000 limit and current balance -₹12,000"
You: "Create a Cash Wallet with ₹3,500 balance"
```

### Step 2: Set Your Monthly Budgets
```
You: "Set an overall monthly budget of ₹40,000"
You: "Set a Food budget of ₹8,000 and Shopping budget of ₹5,000"
```

### Step 3: Register Fixed Bills & SIPs
```
You: "Add recurring Rent of ₹15,000 due on 1st of every month from HDFC"
You: "Add recurring SIP of ₹5,000 due on 5th of every month from HDFC"
You: "Add recurring Spotify subscription of ₹119 on 18th of every month"
```

### Step 4: Daily Telegram Flow
Whenever you spend:
> *"Swiggy ₹340 for dinner"*  
> *"Ola cab to airport ₹650 from GPay"*  
> *"Bought sneakers on Myntra for ₹2,499 with ICICI card"*  
> *"Split ₹1,800 cafe bill with Rohan and Ananya"*

---

## 🔒 Privacy & Safety Guarantee

- **Zero Outbound Calls**: Artha never sends telemetry or financial data outside your VPS.
- **Local SQLite DB**: Everything resides in `/data/artha.db` on your server.
- **Docker Isolated**: Runs in its own minimal container with dropped privileges.
