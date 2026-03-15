"""Convenience loaders for seed data used by mock tools."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

_DIR = Path(__file__).parent


def _load_products() -> List[Dict[str, Any]]:
    with (_DIR / "products.json").open() as f:
        return json.load(f)


def _load_policies() -> List[Dict[str, Any]]:
    with (_DIR / "policies.json").open() as f:
        return json.load(f)


def _load_faqs() -> List[Dict[str, Any]]:
    with (_DIR / "faqs.json").open() as f:
        return json.load(f)


def _load_orders() -> List[Dict[str, Any]]:
    with (_DIR / "orders.json").open() as f:
        return json.load(f)


def _load_promotions() -> List[Dict[str, Any]]:
    with (_DIR / "promotions.json").open() as f:
        return json.load(f)
