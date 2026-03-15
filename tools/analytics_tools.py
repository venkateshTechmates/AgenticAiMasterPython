"""Analytics Agent tools — Text2SQL, sales summaries, inventory health, reports."""
from __future__ import annotations

import random
from typing import Any, Dict, List, Optional


def run_analytics_query(sql_query: str, limit: int = 100) -> Dict[str, Any]:
    """
    Execute a SQL query against the (mock) analytics data warehouse.
    In production: runs against Snowflake or BigQuery.
    """
    return {
        "sql": sql_query,
        "row_count": 5,
        "columns": ["category", "revenue", "orders", "avg_order_value"],
        "rows": [
            ["outerwear",       45820.50, 312, 146.86],
            ["kitchen_appliances", 38200.00, 280, 136.43],
            ["laptops",         79960.00,  40, 1999.00],
            ["audio",           24499.30, 125, 196.00],
            ["bags",            19200.00, 120, 160.00],
        ],
        "query_latency_ms": 240,
        "warehouse": "snowflake_prod",
    }


def get_sales_summary(
    period: str = "last_30_days",
    category: Optional[str] = None,
) -> Dict[str, Any]:
    """Return a sales summary with trend detection."""
    rng = random.Random(hash(period + (category or "")))
    this_period = rng.randint(120_000, 180_000)
    last_period = rng.randint(90_000, 140_000)
    change_pct = round((this_period - last_period) / last_period * 100, 1)
    return {
        "period": period,
        "category_filter": category,
        "revenue_this_period": this_period,
        "revenue_last_period": last_period,
        "change_pct": change_pct,
        "trend": "up" if change_pct > 0 else "down",
        "top_selling_sku": "SKU-1003",
        "top_selling_name": "Apple MacBook Pro 14-inch M3 Pro",
        "anomalies": [
            {
                "type": "spike",
                "description": "Outerwear sales up 34% vs last period — aligned with seasonal weather",
            }
        ] if "jacket" in (category or "") else [],
    }


def get_inventory_health(sku: Optional[str] = None) -> Dict[str, Any]:
    return {
        "report_as_of": "2026-02-24",
        "items_analyzed": 8 if not sku else 1,
        "out_of_stock": [
            {"sku": "SKU-1005", "name": "Sony WH-1000XM5", "restock_eta": "2026-03-10"}
        ],
        "low_stock": [
            {"sku": "SKU-1006", "name": "Coleman Sundome Tent", "units_remaining": 12}
        ],
        "overstock": [],
        "stockout_risk_next_30_days": ["SKU-1008"],
    }


def get_conversion_funnel(period: str = "last_7_days") -> Dict[str, Any]:
    return {
        "period": period,
        "funnel": [
            {"stage": "Visits",        "count": 125_000, "conversion_rate": None},
            {"stage": "Product Views", "count": 82_000,  "conversion_rate": "65.6%"},
            {"stage": "Add to Cart",   "count": 18_500,  "conversion_rate": "22.6%"},
            {"stage": "Checkout",      "count": 9_200,   "conversion_rate": "49.7%"},
            {"stage": "Purchase",      "count": 6_800,   "conversion_rate": "73.9%"},
        ],
        "overall_conversion_rate": "5.4%",
        "benchmark": "5.1%",
    }


def generate_report(
    report_type: str,
    period: str,
    format: str = "json",
) -> Dict[str, Any]:
    return {
        "report_id": f"RPT-{report_type.upper()[:6]}-{period.replace(' ', '_')}",
        "type": report_type,
        "period": period,
        "format": format,
        "status": "generated",
        "download_url": f"https://reports.example.com/{report_type}/{period}.{format}",
        "generated_at": "2026-02-24T12:00:00Z",
    }
