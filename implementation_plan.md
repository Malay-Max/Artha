# Artha 💰 — Personal Finance MCP Server

A self-hosted, privacy-first personal finance MCP server for tracking transactions, budgets, debts, and net worth — designed for Indian users, powered by AI via OpenClaw + Telegram.

> **Artha** (अर्थ) — Sanskrit for "wealth, meaning, purpose"

---

## Architecture

```
You (Telegram)
    │
    ▼
OpenClaw (Gemini 2.5 Flash)
    │ MCP (streamable-http)
    ▼
┌──────────────────────┐
│  Artha MCP Server    │
│  (Python + FastMCP)  │
│  Port 8000           │
│         │            │
│    SQLite DB         │
│  /data/artha.db      │
└──────────────────────┘
    Docker container
    on your VPS
```

**Tech Stack:**
- **Python 3.12** + **FastMCP** (MCP server framework)
- **SQLite** (zero-config, file-based database)
- **Docker** (sidecar container alongside OpenClaw)
- **No external API calls** — 100% self-hosted, your financial data never leaves your VPS

---

## Feature Modules

### 1. 🏦 Accounts & Wallets

Track balances across all your money sources.

| Feature | Description |
|:---|:---|
| Multiple account types | Bank accounts, credit cards, cash wallets, digital wallets (GPay, Paytm, PhonePe) |
| Balance tracking | Auto-updated from transactions; manual adjustment supported |
| Credit card limits | Track credit limit, available credit, statement due date |
| Account metadata | Bank name, last 4 digits, color/icon for identification |

**MCP Tools:**
- `artha__create_account` (name, type, balance, currency, metadata)
- `artha__list_accounts`
- `artha__get_account` (account_id)
- `artha__update_account` (account_id, fields)
- `artha__delete_account` (account_id)
- `artha__get_net_worth` — sum of all accounts (assets minus credit card dues)

---

### 2. 💸 Transactions

The core of the system — every rupee tracked.

| Feature | Description |
|:---|:---|
| Income & expense | Both directions, auto-updates account balance |
| Transfers | Move money between your own accounts (bank → wallet, etc.) |
| Multi-field | Amount, description, category, account, date, tags, notes |
| Smart defaults | If no account specified, defaults to primary account; if no date, uses today |
| Search & filter | By date range, category, account, amount range, keyword, tags |

**MCP Tools:**
- `artha__add_transaction` (amount, description, type, category, account, date, tags, notes)
- `artha__list_transactions` (date_from, date_to, category, account, type, limit, offset, search)
- `artha__get_transaction` (transaction_id)
- `artha__update_transaction` (transaction_id, fields)
- `artha__delete_transaction` (transaction_id)
- `artha__transfer` (from_account, to_account, amount, description, date)

---

### 3. 🏷️ Categories

Organize spending into meaningful buckets.

| Feature | Description |
|:---|:---|
| Hierarchical | Parent → child categories (Food → Groceries, Food → Dining Out, Food → Delivery) |
| Pre-loaded Indian defaults | UPI, Rent, EMI, SIP, Groceries, Fuel, Electricity, Mobile Recharge, Swiggy/Zomato, Ola/Uber, etc. |
| Custom categories | Create your own at any time |
| Category type | Income vs Expense categories |

**MCP Tools:**
- `artha__list_categories` (type)
- `artha__create_category` (name, parent_id, type, icon)
- `artha__update_category` (category_id, fields)
- `artha__delete_category` (category_id)

**Pre-loaded Categories:**

```
📥 Income
├── Salary
├── Freelance
├── Interest
├── Dividends
├── Cashback / Rewards
└── Other Income

📤 Expenses
├── 🏠 Housing
│   ├── Rent
│   ├── Maintenance
│   └── Home Supplies
├── 🍔 Food
│   ├── Groceries
│   ├── Dining Out
│   ├── Delivery (Swiggy/Zomato)
│   └── Chai / Coffee / Snacks
├── 🚗 Transport
│   ├── Fuel
│   ├── Ola / Uber
│   ├── Metro / Bus
│   └── Parking / Toll
├── 📱 Bills & Utilities
│   ├── Electricity
│   ├── Mobile Recharge
│   ├── Internet / Broadband
│   ├── Water
│   └── Gas
├── 🛒 Shopping
│   ├── Clothing
│   ├── Electronics
│   └── Amazon / Flipkart
├── 💊 Health
│   ├── Medicine
│   ├── Doctor / Hospital
│   └── Health Insurance
├── 🎓 Education
│   ├── Courses / Books
│   └── Subscriptions
├── 🎬 Entertainment
│   ├── Movies / OTT
│   ├── Gaming
│   └── Outings
├── 💰 Financial
│   ├── EMI
│   ├── SIP / Mutual Fund
│   ├── Insurance Premium
│   ├── Credit Card Payment
│   └── Loan Repayment
├── 🎁 Gifts & Donations
├── ✈️ Travel
└── 📦 Miscellaneous
```

---

### 4. 📊 Budgets

Set spending limits and track adherence.

| Feature | Description |
|:---|:---|
| Per-category budgets | Set monthly limit per category (e.g., Food: ₹8,000/month) |
| Overall monthly budget | Total spending cap |
| Status tracking | Spent vs budget, percentage used, days remaining |
| Alerts | Flag when 80% or 100% exceeded |

**MCP Tools:**
- `artha__set_budget` (category, monthly_limit, month, year)
- `artha__get_budget_status` (month, year) — returns all budgets with spent vs limit
- `artha__delete_budget` (budget_id)

---

### 5. 🤝 Split Bills & Debts

Track who owes whom — the Splitwise killer.

| Feature | Description |
|:---|:---|
| People registry | Track friends, family, roommates |
| Split a bill | Split equally, by percentage, or custom amounts |
| Debt ledger | Running balance of who owes you and whom you owe |
| Settle up | Record a payment that clears or reduces a debt |
| Group splits | Split among multiple people at once |

**MCP Tools:**
- `artha__create_person` (name, phone, notes)
- `artha__list_people`
- `artha__split_bill` (total_amount, description, paid_by, split_among, split_type, category)
- `artha__list_debts` — who owes you and whom you owe (net balances)
- `artha__get_debt_with` (person_id) — detailed history with one person
- `artha__settle_debt` (person_id, amount, method)

---

### 6. 🔄 Recurring Payments

Never forget a bill or subscription.

| Feature | Description |
|:---|:---|
| Define recurring | Amount, category, frequency (monthly/weekly/yearly/custom), next due date |
| Auto-remind | Flag upcoming payments due in next N days |
| Auto-log | Optionally auto-create the transaction when due |
| Track subscriptions | Netflix, Spotify, AWS, gym, etc. with renewal dates |

**MCP Tools:**
- `artha__create_recurring` (description, amount, category, account, frequency, next_due, auto_log)
- `artha__list_recurring`
- `artha__update_recurring` (recurring_id, fields)
- `artha__delete_recurring` (recurring_id)
- `artha__get_upcoming_payments` (days_ahead) — what's due in the next N days
- `artha__process_recurring` — auto-log any overdue recurring transactions

---

### 7. 📈 Reports & Analytics

Make sense of your money.

| Feature | Description |
|:---|:---|
| Monthly summary | Total income, total expenses, savings, savings rate |
| Category breakdown | Spending per category with percentages |
| Trends | This month vs last month, month-over-month comparison |
| Top expenses | Largest individual transactions in a period |
| Daily average | Average daily spend for a given month |
| Account-wise spending | Which account/card did you spend most from |

**MCP Tools:**
- `artha__get_summary` (month, year) — income, expenses, savings, savings rate
- `artha__get_category_breakdown` (month, year) — pie-chart-style breakdown
- `artha__get_trends` (months) — last N months comparison
- `artha__get_top_expenses` (month, year, limit)
- `artha__get_daily_average` (month, year)
- `artha__get_account_summary` (account_id, month, year)

---

### 8. 📥 CSV Import [WILL IMPLEMENT THIS FEATURE LATER]

Bulk-import bank statements.

| Feature | Description |
|:---|:---|
| Indian bank formats | Pre-built parsers for HDFC, SBI, ICICI, Kotak, Axis CSV/XLS formats |
| Auto-categorization | AI (Gemini via OpenClaw) categorizes transactions based on description |
| Duplicate detection | Skip transactions already imported (by date + amount + description hash) |
| Dry-run mode | Preview what would be imported before committing |

**MCP Tools:**
- `artha__import_csv` (file_content, bank_format, account_id, dry_run)
- `artha__list_bank_formats` — show supported CSV formats

---

### 9. 📤 Data Export

Get your data out anytime.

**MCP Tools:**
- `artha__export_transactions` (date_from, date_to, format) — returns CSV/JSON

---

### 10. 🏷️ Tags

Flexible cross-cutting labels beyond categories.

| Feature | Description |
|:---|:---|
| Multi-tag | A transaction can have multiple tags (e.g., "trip-goa", "tax-deductible", "reimbursable") |
| Filter by tags | Query transactions by tag |

**MCP Tools:**
- `artha__list_tags`
- `artha__create_tag` (name)
- `artha__delete_tag` (tag_id)

---

## Database Schema

```mermaid
erDiagram
    accounts {
        int id PK
        string name
        string type "bank|credit_card|cash|digital_wallet"
        float balance
        string currency "INR"
        float credit_limit "nullable, for credit cards"
        string bank_name "nullable"
        string last_four "nullable"
        string color "nullable"
        bool is_primary
        datetime created_at
        datetime updated_at
    }

    categories {
        int id PK
        string name
        string type "income|expense"
        int parent_id FK "nullable, self-referencing"
        string icon "nullable"
    }

    transactions {
        int id PK
        float amount
        string type "income|expense|transfer"
        string description
        int category_id FK
        int account_id FK
        int to_account_id FK "nullable, for transfers"
        date date
        string notes "nullable"
        string import_hash "nullable, for dedup"
        datetime created_at
    }

    transaction_tags {
        int transaction_id FK
        int tag_id FK
    }

    tags {
        int id PK
        string name
    }

    budgets {
        int id PK
        int category_id FK "nullable, null = overall"
        float monthly_limit
        int month
        int year
    }

    people {
        int id PK
        string name
        string phone "nullable"
        string notes "nullable"
    }

    debts {
        int id PK
        int person_id FK
        float amount "positive = they owe you, negative = you owe them"
        string description
        int transaction_id FK "nullable, linked transaction"
        date date
        string type "split|settlement|manual"
    }

    recurring {
        int id PK
        string description
        float amount
        int category_id FK
        int account_id FK
        string frequency "monthly|weekly|yearly|custom"
        int frequency_days "nullable, for custom"
        date next_due
        bool auto_log
        bool is_active
    }

    accounts ||--o{ transactions : "has"
    categories ||--o{ transactions : "categorized as"
    transactions ||--o{ transaction_tags : "tagged"
    tags ||--o{ transaction_tags : "applied to"
    categories ||--o{ budgets : "budget for"
    people ||--o{ debts : "owes/owed"
    categories ||--o{ recurring : "categorized as"
    accounts ||--o{ recurring : "paid from"
```

---

## Complete MCP Tool List (52 tools)

| # | Tool | Module |
|:--|:---|:---|
| 1 | `artha__create_account` | Accounts |
| 2 | `artha__list_accounts` | Accounts |
| 3 | `artha__get_account` | Accounts |
| 4 | `artha__update_account` | Accounts |
| 5 | `artha__delete_account` | Accounts |
| 6 | `artha__get_net_worth` | Accounts |
| 7 | `artha__add_transaction` | Transactions |
| 8 | `artha__list_transactions` | Transactions |
| 9 | `artha__get_transaction` | Transactions |
| 10 | `artha__update_transaction` | Transactions |
| 11 | `artha__delete_transaction` | Transactions |
| 12 | `artha__transfer` | Transactions |
| 13 | `artha__list_categories` | Categories |
| 14 | `artha__create_category` | Categories |
| 15 | `artha__update_category` | Categories |
| 16 | `artha__delete_category` | Categories |
| 17 | `artha__set_budget` | Budgets |
| 18 | `artha__get_budget_status` | Budgets |
| 19 | `artha__delete_budget` | Budgets |
| 20 | `artha__create_person` | Split & Debts |
| 21 | `artha__list_people` | Split & Debts |
| 22 | `artha__split_bill` | Split & Debts |
| 23 | `artha__list_debts` | Split & Debts |
| 24 | `artha__get_debt_with` | Split & Debts |
| 25 | `artha__settle_debt` | Split & Debts |
| 26 | `artha__create_recurring` | Recurring |
| 27 | `artha__list_recurring` | Recurring |
| 28 | `artha__update_recurring` | Recurring |
| 29 | `artha__delete_recurring` | Recurring |
| 30 | `artha__get_upcoming_payments` | Recurring |
| 31 | `artha__process_recurring` | Recurring |
| 32 | `artha__get_summary` | Reports |
| 33 | `artha__get_category_breakdown` | Reports |
| 34 | `artha__get_trends` | Reports |
| 35 | `artha__get_top_expenses` | Reports |
| 36 | `artha__get_daily_average` | Reports |
| 37 | `artha__get_account_summary` | Reports |
| 38 | `artha__import_csv` | Import |
| 39 | `artha__list_bank_formats` | Import |
| 40 | `artha__export_transactions` | Export |
| 41 | `artha__list_tags` | Tags |
| 42 | `artha__create_tag` | Tags |
| 43 | `artha__delete_tag` | Tags |

> [!NOTE]
> Tools 44-52 are reserved for future modules (savings goals, investments, tax tracking).

---

## Docker Deployment

### `docker-compose.yml` (add to your OpenClaw stack)

```yaml
  artha:
    build: ./artha
    container_name: artha
    restart: unless-stopped
    volumes:
      - ./artha/data:/data
    environment:
      - ARTHA_DB_PATH=/data/artha.db
      - ARTHA_PORT=8000
      - ARTHA_AUTH_TOKEN=${ARTHA_API_TOKEN}
    ports:
      - "127.0.0.1:8000:8000"
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
```

### OpenClaw `openclaw.json` Addition

```json
"artha": {
  "enabled": true,
  "transport": "streamable-http",
  "url": "http://artha:8000/mcp",
  "headers": {
    "Authorization": "Bearer ${ARTHA_API_TOKEN}",
    "Accept": "application/json, text/event-stream"
  }
}
```

---

## Example Telegram Conversations

```
You:  I spent 450 on Swiggy for dinner
Claw: 🍔 Logged ₹450 to Food → Delivery (Swiggy/Zomato) from HDFC Bank.
      Today's food spend: ₹780 | Monthly food budget: ₹6,200/₹8,000 (77%)

You:  Split last night's dinner bill of 2400 between me, Rahul and Priya
Claw: 🤝 Split ₹2,400 three ways (₹800 each).
      • Rahul owes you ₹800
      • Priya owes you ₹800
      Logged ₹800 expense for your share under Food → Dining Out.

You:  How much does Rahul owe me total?
Claw: Rahul owes you ₹2,350 total:
      • ₹800 — Dinner at BBQ Nation (Aug 29)
      • ₹550 — Movie tickets (Aug 22)
      • ₹1,000 — Goa trip fuel (Aug 15)

You:  What's my budget status this month?
Claw: 📊 August 2026 Budget Status:
      🟢 Housing:     ₹12,000 / ₹15,000 (80%)
      🟡 Food:        ₹7,200 / ₹8,000  (90%) ⚠️
      🟢 Transport:   ₹1,800 / ₹3,000  (60%)
      🔴 Shopping:    ₹5,500 / ₹4,000  (137%) 🚨 Over budget!
      🟢 Overall:     ₹38,000 / ₹50,000 (76%)

You:  What bills are coming up?
Claw: 📅 Upcoming in the next 7 days:
      • Sep 1 — Rent ₹15,000 (HDFC Bank)
      • Sep 1 — Netflix ₹649 (ICICI Credit Card)
      • Sep 3 — Electricity ~₹1,200 (HDFC Bank)
      • Sep 5 — SIP ₹5,000 (auto-debit)

You:  Show me my net worth
Claw: 💰 Net Worth: ₹3,42,500
      🏦 HDFC Savings:      ₹1,85,000
      🏦 SBI Savings:        ₹92,000
      💳 ICICI Credit Card:  -₹12,500 (due Sep 15)
      💵 Cash Wallet:        ₹3,000
      📱 GPay Balance:       ₹75,000
```

---

## Implementation Phases

### Phase 1 — Core (MVP)
- [ ] Project scaffolding (FastMCP + SQLite + Docker)
- [ ] Accounts module (CRUD + net worth)
- [ ] Transactions module (add, list, search, transfer)
- [ ] Categories module (CRUD + pre-loaded Indian defaults)
- [ ] Tags module
- [ ] Auth (Bearer token)
- [ ] Docker deployment + OpenClaw integration

### Phase 2 — Budgets & Reports
- [ ] Budgets module (set, status, alerts)
- [ ] Reports module (summary, breakdown, trends, top expenses, daily average)

### Phase 3 — Social & Recurring
- [ ] People module
- [ ] Split bills & debt tracking
- [ ] Settle up
- [ ] Recurring payments (CRUD + upcoming + auto-log)

### Phase 4 — Import & Polish
- [ ] CSV import with Indian bank format parsers (HDFC, SBI, ICICI, Kotak) [NO NEED FOR THE CSV PARSER FOR NOW]
- [ ] Duplicate detection
- [ ] Export (CSV/JSON)
- [ ] TOOLS.md update for OpenClaw personality context

---

## Open Questions

> [!IMPORTANT]
> 1. **Where should the Artha code live?** Options:
>    - Inside `~/stacks/openclaw/artha/` on your VPS (alongside OpenClaw)
>    - A separate Git repo (e.g., `github.com/your-username/artha`) that you clone to the VPS [GIT REPO. WILL CLONE TO MY VPS LATER]
>
> 2. **Do you want me to build this in your current workspace** so you can develop/test locally and then deploy to VPS? Or should I provide files for you to create directly on the VPS? [YES]
>
> 3. **Which Indian banks do you actively use?** (So I can prioritize CSV parsers — HDFC, SBI, ICICI, Kotak, Axis, etc.) [DROP THE CSV PARSER FEATURE FOR NOW]
>
> 4. **Any other features** you'd want that aren't covered above?

---

## Security Model

| Layer | Protection |
|:---|:---|
| **Self-hosted SQLite** | Your financial data never leaves your VPS |
| **No external API calls** | Artha makes zero outbound network requests |
| **Bearer token auth** | Only OpenClaw (with the correct token) can call Artha |
| **Docker isolation** | Runs in its own container with `cap_drop: ALL` |
| **No filesystem access** | Only the `/data` volume is mounted |
| **Localhost only** | Port 8000 bound to `127.0.0.1` — not exposed to internet |
