# Artha 💰

> **अर्थ** — Sanskrit for "wealth, meaning, purpose"

A self-hosted, privacy-first personal finance MCP server for tracking transactions, budgets, debts, and net worth — designed for Indian users.

## Features

- 🏦 **Accounts & Wallets** — Track bank accounts, credit cards, cash, UPI wallets
- 💸 **Transactions** — Log income, expenses, transfers with categories and tags
- 🏷️ **Categories** — Hierarchical categories pre-loaded with Indian defaults (Swiggy, Ola, EMI, SIP, etc.)
- 📊 **Budgets** — Set monthly spending limits with real-time tracking
- 🤝 **Split Bills & Debts** — Track who owes whom, split bills, settle up
- 🔄 **Recurring Payments** — Never forget a bill or subscription
- 📈 **Reports & Analytics** — Monthly summaries, category breakdowns, trends
- 📤 **Data Export** — Export your data as CSV or JSON anytime
- 🏷️ **Tags** — Flexible cross-cutting labels (trip-goa, tax-deductible, reimbursable)

## Architecture

```mermaid
graph TD
    Client[MCP Client] -->|FastMCP| Server[Artha Server]
    Server --> Tools[Tool Modules]
    Tools --> DB[(SQLite Database)]
```

## Quick Start

### Docker (Recommended)

1. Clone this repo
2. Copy `.env.example` to `.env` and set your `ARTHA_AUTH_TOKEN`
3. Run: `docker-compose up -d`
4. Artha is now running at `http://localhost:8000/mcp`

### Development

```bash
pip install -e .
export ARTHA_AUTH_TOKEN=dev-token
artha
```

### Docker Network Setup

To allow OpenClaw and Artha to communicate via container DNS (`http://artha:8000/mcp`):

1. Create a shared Docker network (if not already created):
   ```bash
   docker network create openclaw-net
   ```
2. Make sure your OpenClaw container is also connected to `openclaw-net`.
3. Start Artha:
   ```bash
   docker-compose up -d
   ```

## OpenClaw Integration

Add to your `openclaw.json`:
```json
{
  "mcp": {
    "artha": {
      "enabled": true,
      "transport": "streamable-http",
      "url": "http://artha:8000/mcp",
      "headers": {
        "Authorization": "Bearer ${ARTHA_API_TOKEN}",
        "Accept": "application/json, text/event-stream"
      }
    }
  }
}
```

## Security

- 🔒 Self-hosted SQLite — your data never leaves your server
- 🚫 Zero external API calls
- 🔑 Bearer token authentication
- 🐳 Docker isolation with minimal privileges
- 🏠 Localhost-only binding

## MCP Tools (43 tools)

| Module | Tools |
|---|---|
| **Accounts** | `artha__list_accounts`, `artha__get_account`, `artha__create_account`, `artha__update_account`, `artha__delete_account` |
| **Transactions** | `artha__list_transactions`, `artha__get_transaction`, `artha__create_transaction`, `artha__update_transaction`, `artha__delete_transaction` |
| **Categories** | `artha__list_categories`, `artha__get_category`, `artha__create_category`, `artha__update_category`, `artha__delete_category` |
| **Tags** | `artha__list_tags`, `artha__get_tag`, `artha__create_tag`, `artha__update_tag`, `artha__delete_tag`, `artha__assign_tag`, `artha__remove_tag` |
| **Budgets** | `artha__list_budgets`, `artha__get_budget`, `artha__create_budget`, `artha__update_budget`, `artha__delete_budget` |
| **Reports** | `artha__get_monthly_summary`, `artha__get_category_breakdown`, `artha__get_net_worth`, `artha__get_spending_trends` |
| **People** | `artha__list_people`, `artha__get_person`, `artha__create_person`, `artha__update_person`, `artha__delete_person` |
| **Debts** | `artha__list_debts`, `artha__get_debt`, `artha__add_debt`, `artha__settle_debt` |
| **Recurring** | `artha__list_recurring`, `artha__create_recurring`, `artha__update_recurring`, `artha__delete_recurring` |
| **Export** | `artha__export_transactions` |

## License

MIT
