"""
Knowledge base loader.

Reads seed JSON files, converts them into RawDocuments, chunks them,
adds embeddings to the vector store, and rebuilds the hybrid retriever.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Dict, List

from rag.chunker import RawDocument, chunk_documents
from rag.retriever import rebuild_retriever
from rag.vector_store import get_vector_store

logger = logging.getLogger(__name__)

SEED_DATA_DIR = Path(__file__).parent / "seed_data"


# ── Converters ────────────────────────────────────────────────────────────────

def _product_to_doc(product: Dict[str, Any]) -> RawDocument:
    attrs = product.get("attributes", {})
    attr_text = " ".join(f"{k}: {v}" for k, v in attrs.items())
    full_text = (
        f"Product: {product['name']}\n"
        f"Brand: {product['brand']} | Category: {product['category']}\n"
        f"Price: ${product['price']} | In Stock: {product['in_stock']}\n"
        f"Rating: {product['rating']} ({product['review_count']} reviews)\n"
        f"Attributes: {attr_text}\n"
        f"Tags: {', '.join(product.get('tags', []))}\n"
        f"Description: {product['description']}"
    )
    return RawDocument(
        source_id=product["id"],
        source_type="product_catalog",
        agent_scope=["search_agent", "catalog_agent", "recommendation_agent"],
        text=full_text,
        metadata={
            "product_id": product["id"],
            "category": product["category"],
            "brand": product["brand"],
            "price": product["price"],
            "in_stock": product["in_stock"],
            "rating": product["rating"],
        },
    )


def _policy_to_doc(policy: Dict[str, Any]) -> RawDocument:
    full_text = f"Policy: {policy['title']}\n\n{policy['content']}"
    return RawDocument(
        source_id=policy["id"],
        source_type="policy",
        agent_scope=policy["agent_scope"],
        text=full_text,
        metadata={"category": policy.get("category", ""), "title": policy["title"]},
    )


def _faq_to_doc(faq: Dict[str, Any]) -> RawDocument:
    full_text = f"Q: {faq['question']}\nA: {faq['answer']}"
    return RawDocument(
        source_id=faq["id"],
        source_type="faq",
        agent_scope=faq["agent_scope"],
        text=full_text,
        metadata={"category": faq.get("category", "")},
    )


def _order_to_doc(order: Dict[str, Any]) -> RawDocument:
    items_text = "; ".join(
        f"{i['name']} x{i['qty']} @ ${i['price']}"
        for i in order.get("items", [])
    )
    full_text = (
        f"Order #{order['order_id']} | Status: {order['status']}\n"
        f"Carrier: {order.get('carrier', 'N/A')} | Tracking: {order.get('tracking_number', 'N/A')}\n"
        f"Placed: {order.get('placed_at', '')} | Shipped: {order.get('shipped_at', '')}\n"
        f"Estimated Delivery: {order.get('estimated_delivery', order.get('delivered_at', 'N/A'))}\n"
        f"Items: {items_text}\n"
        f"Total: ${order.get('total', 0):.2f}"
    )
    return RawDocument(
        source_id=f"order-{order['order_id']}",
        source_type="order",
        agent_scope=["order_agent"],
        text=full_text,
        metadata={
            "order_id": order["order_id"],
            "user_id": order.get("user_id", ""),
            "status": order["status"],
        },
    )


def _promo_to_doc(promo: Dict[str, Any]) -> RawDocument:
    full_text = (
        f"Promotion Code: {promo['promo_id']}\n"
        f"Description: {promo['description']}\n"
        f"Type: {promo['type']} | Status: {promo['status']}\n"
        f"Valid: {promo['valid_from']} to {promo['valid_until']}\n"
        f"Min Order: ${promo['min_order_value']} | Categories: {', '.join(promo['applicable_categories'])}"
    )
    return RawDocument(
        source_id=promo["promo_id"],
        source_type="promotion",
        agent_scope=["pricing_agent", "support_agent"],
        text=full_text,
        metadata={"promo_id": promo["promo_id"], "status": promo["status"]},
    )


# ── Main loader ───────────────────────────────────────────────────────────────

def load_knowledge_base(seed_dir: Path = SEED_DATA_DIR) -> None:
    """
    Load all seed data into the in-memory vector store and rebuild the retriever.
    Call this once at application startup (see main.py lifespan).
    """
    vs = get_vector_store()
    vs.clear()

    raw_docs: List[RawDocument] = []

    def _load(filename: str) -> List[Dict[str, Any]]:
        path = seed_dir / filename
        if not path.exists():
            logger.warning("Seed file not found: %s", path)
            return []
        with path.open() as f:
            return json.load(f)

    for product in _load("products.json"):
        raw_docs.append(_product_to_doc(product))

    for policy in _load("policies.json"):
        raw_docs.append(_policy_to_doc(policy))

    for faq in _load("faqs.json"):
        raw_docs.append(_faq_to_doc(faq))

    for order in _load("orders.json"):
        raw_docs.append(_order_to_doc(order))

    for promo in _load("promotions.json"):
        raw_docs.append(_promo_to_doc(promo))

    chunks = chunk_documents(raw_docs, chunk_size=200, overlap=30)
    vs.add_chunks(chunks)
    rebuild_retriever()

    logger.info(
        "Knowledge base loaded: %d source docs → %d chunks (vector store size: %d)",
        len(raw_docs),
        len(chunks),
        len(vs),
    )
