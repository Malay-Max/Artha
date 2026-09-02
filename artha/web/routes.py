import os
import pathlib
from datetime import date
from typing import Optional

from fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response

from artha.tools.accounts import get_net_worth, list_accounts
from artha.tools.budgets import get_budget_status
from artha.tools.categories import list_categories
from artha.tools.debts import get_debt_with, list_debts
from artha.tools.export import export_transactions
from artha.tools.recurring import get_upcoming_payments, list_recurring
from artha.tools.reports import (
    get_account_ledger,
    get_account_summary,
    get_category_breakdown,
    get_daily_average,
    get_summary,
    get_top_expenses,
    get_trends,
)
from artha.tools.tags import list_tags
from artha.tools.transactions import list_transactions

STATIC_DIR = pathlib.Path(__file__).parent / "static"

NO_CACHE_HEADERS = {
    "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}


def _api_json(data: dict, status_code: int = 200) -> JSONResponse:
    """Return JSON response with strict no-cache headers."""
    return JSONResponse(data, status_code=status_code, headers=NO_CACHE_HEADERS)


def register_web_routes(mcp: FastMCP):
    """Register all web dashboard and REST API routes on the FastMCP app."""

    @mcp.custom_route("/", methods=["GET"])
    @mcp.custom_route("/dashboard", methods=["GET"])
    async def dashboard_view(request: Request):
        """Serve the single-page dashboard HTML."""
        html_file = STATIC_DIR / "index.html"
        if html_file.exists():
            content = html_file.read_text(encoding="utf-8")
            return HTMLResponse(content, headers=NO_CACHE_HEADERS)
        return HTMLResponse("<h1>Artha Dashboard</h1><p>Static files not found.</p>", status_code=404)

    @mcp.custom_route("/static/app.js", methods=["GET"])
    async def static_js(request: Request):
        js_file = STATIC_DIR / "app.js"
        if js_file.exists():
            return Response(js_file.read_text(encoding="utf-8"), media_type="application/javascript", headers=NO_CACHE_HEADERS)
        return Response("// app.js not found", status_code=404)

    @mcp.custom_route("/static/style.css", methods=["GET"])
    async def static_css(request: Request):
        css_file = STATIC_DIR / "style.css"
        if css_file.exists():
            return Response(css_file.read_text(encoding="utf-8"), media_type="text/css", headers=NO_CACHE_HEADERS)
        return Response("/* style.css not found */", status_code=404)

    # ── REST API Endpoints ──────────────────────────────────────────────

    @mcp.custom_route("/api/overview", methods=["GET"])
    async def api_overview(request: Request):
        """Combined overview endpoint for fast initial dashboard load."""
        today = date.today()
        month = int(request.query_params.get("month", today.month))
        year = int(request.query_params.get("year", today.year))

        nw = get_net_worth()
        summary = get_summary(month=month, year=year)
        budget_status = get_budget_status(month=month, year=year)
        recent_txs = list_transactions(limit=15)
        categories = get_category_breakdown(month=month, year=year, type="expense")
        upcoming = get_upcoming_payments(days_ahead=30)

        return _api_json({
            "status": "success",
            "period": {"month": month, "year": year},
            "net_worth": nw,
            "summary": summary.get("summary", {}),
            "budgets": budget_status.get("budgets", []),
            "recent_transactions": recent_txs.get("transactions", []),
            "top_categories": categories.get("breakdown", [])[:5],
            "upcoming_bills_count": len(upcoming.get("upcoming", [])),
        })

    @mcp.custom_route("/api/accounts", methods=["GET"])
    async def api_accounts(request: Request):
        """List all accounts with asset/liability breakdown and available credit."""
        acc_data = list_accounts()
        nw = get_net_worth()
        return _api_json({
            "status": "success",
            "accounts": acc_data.get("accounts", []),
            "net_worth": nw,
        })

    @mcp.custom_route("/api/accounts/{account_id:int}/ledger", methods=["GET"])
    async def api_account_ledger(request: Request):
        """Get chronological transaction ledger with running balance for an account."""
        account_id = request.path_params.get("account_id")
        limit = int(request.query_params.get("limit", 100))
        ledger = get_account_ledger(account_id=account_id, limit=limit)
        return _api_json(ledger)

    @mcp.custom_route("/api/transactions", methods=["GET"])
    async def api_transactions(request: Request):
        """Search and filter transactions with pagination."""
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        category_id = int(request.query_params["category_id"]) if "category_id" in request.query_params and request.query_params["category_id"] else None
        account_id = int(request.query_params["account_id"]) if "account_id" in request.query_params and request.query_params["account_id"] else None
        tx_type = request.query_params.get("type")
        search = request.query_params.get("search")
        tag = request.query_params.get("tag")
        limit = int(request.query_params.get("limit", 20))
        offset = int(request.query_params.get("offset", 0))

        result = list_transactions(
            date_from=date_from,
            date_to=date_to,
            category_id=category_id,
            account_id=account_id,
            type=tx_type,
            search=search,
            tag=tag,
            limit=limit,
            offset=offset,
        )
        return _api_json(result)

    @mcp.custom_route("/api/analytics", methods=["GET"])
    async def api_analytics(request: Request):
        """Analytics endpoint for charts (categories, trends, daily spend, top expenses)."""
        today = date.today()
        month = int(request.query_params.get("month", today.month))
        year = int(request.query_params.get("year", today.year))
        months_trend = int(request.query_params.get("months", 6))

        breakdown = get_category_breakdown(month=month, year=year, type="expense")
        trends = get_trends(months=months_trend)
        daily_avg = get_daily_average(month=month, year=year)
        top_expenses = get_top_expenses(month=month, year=year, limit=8)

        return _api_json({
            "status": "success",
            "period": {"month": month, "year": year},
            "category_breakdown": breakdown.get("breakdown", []),
            "trends": trends.get("trends", []),
            "daily_average": daily_avg,
            "top_expenses": top_expenses.get("top_expenses", []),
        })

    @mcp.custom_route("/api/budgets", methods=["GET"])
    async def api_budgets(request: Request):
        """Budgets endpoint with burn rates and status."""
        today = date.today()
        month = int(request.query_params.get("month", today.month))
        year = int(request.query_params.get("year", today.year))
        data = get_budget_status(month=month, year=year)
        return _api_json(data)

    @mcp.custom_route("/api/debts", methods=["GET"])
    async def api_debts(request: Request):
        """Debts and social splits endpoint."""
        debts = list_debts()
        return _api_json(debts)

    @mcp.custom_route("/api/debts/{person_id:int}", methods=["GET"])
    async def api_person_debts(request: Request):
        """Detailed history with a specific person."""
        person_id = request.path_params.get("person_id")
        history = get_debt_with(person_id=person_id)
        return _api_json(history)

    @mcp.custom_route("/api/recurring", methods=["GET"])
    async def api_recurring(request: Request):
        """Recurring payments, subscriptions, and upcoming bills."""
        rec_data = list_recurring()
        up_data = get_upcoming_payments(days_ahead=30)
        
        all_recurring = rec_data.get("recurring", [])
        
        # Calculate normalized monthly cost
        monthly_cost = 0.0
        for r in all_recurring:
            if not r.get("is_active"):
                continue
            amt = float(r.get("amount", 0))
            freq = r.get("frequency", "monthly")
            if freq == "monthly":
                monthly_cost += amt
            elif freq == "yearly":
                monthly_cost += amt / 12.0
            elif freq == "quarterly":
                monthly_cost += amt / 3.0
            elif freq == "weekly":
                monthly_cost += amt * 4.33
            elif freq == "daily":
                monthly_cost += amt * 30.0

        return _api_json({
            "status": "success",
            "total_count": len(all_recurring),
            "monthly_burn": round(monthly_cost, 2),
            "recurring": all_recurring,
            "upcoming": up_data.get("upcoming", []),
        })

    @mcp.custom_route("/api/tags", methods=["GET"])
    async def api_tags(request: Request):
        """List all tags with usage counts."""
        tags = list_tags()
        return _api_json(tags)

    @mcp.custom_route("/api/export", methods=["GET"])
    async def api_export(request: Request):
        """Export transactions directly as CSV or JSON file download."""
        fmt = request.query_params.get("format", "csv").lower()
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")
        
        res = export_transactions(date_from=date_from, date_to=date_to, format=fmt)
        
        if fmt == "csv":
            csv_data = res.get("data", "")
            return Response(
                csv_data,
                media_type="text/csv",
                headers={
                    "Content-Disposition": 'attachment; filename="artha_transactions.csv"',
                    **NO_CACHE_HEADERS
                }
            )
        else:
            json_data = res.get("data", [])
            return Response(
                str(json_data),
                media_type="application/json",
                headers={
                    "Content-Disposition": 'attachment; filename="artha_transactions.json"',
                    **NO_CACHE_HEADERS
                }
            )

    @mcp.custom_route("/api/categories", methods=["GET"])
    async def api_categories(request: Request):
        """Hierarchical category tree."""
        cat_type = request.query_params.get("type")
        cats = list_categories(type=cat_type)
        return _api_json(cats)
