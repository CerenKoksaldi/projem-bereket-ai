"""Akıllı Bundle Motoru (Phase 18).

Basket analysis (same-order co-purchase pairs) + kategorik Jaccard fallback
ile en iyi ürün bundle önerilerini üretir.
"""

from __future__ import annotations

import json
from typing import Any

import structlog
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.product import Product
from app.schemas.bundle import BundleProductSummary, BundleRecommendation, BundleRecommendationList

log = structlog.get_logger()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _jaccard_similarity(tags_a: Any, tags_b: Any) -> float:
    """Compute Jaccard similarity between two tag collections.

    Accepts JSON strings or Python lists. Returns float in [0.0, 1.0].
    Returns 0.0 when either side is empty or unparseable.
    """

    def to_set(t: Any) -> set:
        if isinstance(t, str):
            try:
                t = json.loads(t)
            except Exception:  # noqa: BLE001
                return set()
        return set(t) if isinstance(t, list) else set()

    set_a = to_set(tags_a)
    set_b = to_set(tags_b)
    if not set_a or not set_b:
        return 0.0
    intersection = len(set_a & set_b)
    union = len(set_a | set_b)
    return intersection / union if union > 0 else 0.0


def _discount_pct(confidence: float) -> int:
    """Map confidence score to suggested discount percentage.

    >= 0.6 → 15%, >= 0.4 → 12%, else → 8%.
    """
    if confidence >= 0.6:
        return 15
    if confidence >= 0.4:
        return 12
    return 8


def _make_summary(product: Product) -> BundleProductSummary:
    return BundleProductSummary(
        id=int(product.id),
        name=product.name,
        price_cents=int(product.price_cents),
        category=product.category or None,
    )


# ---------------------------------------------------------------------------
# Core service
# ---------------------------------------------------------------------------


async def compute_bundle_recommendations(
    db: AsyncSession,
    top_n: int = 5,
    profile_id: int = 1,
) -> BundleRecommendationList:
    """Return bundle recommendations via basket analysis + categorical fallback.

    Step 1 — Basket analysis:
      Co-purchase pair query on order_items joined with itself.
      Threshold: pair_count >= 2 (mock data has fewer repeat orders than prod).
      Confidence = pair_count / min(single_a_count, single_b_count).

    Step 2 — Categorical fallback:
      If basket pairs < top_n, pad with same-category Jaccard pairs.
      source = "categorical", co_purchase_count = 0, confidence = jaccard * 0.5.

    Step 3 — Merge, sort by confidence DESC, return top_n.
    """
    # -----------------------------------------------------------------------
    # Step 1: Basket analysis via raw SQL (ORM can't express the self-join neatly)
    # -----------------------------------------------------------------------
    pair_sql = text(
        """
        SELECT
            oi1.product_id AS pid1,
            oi2.product_id AS pid2,
            COUNT(*) AS pair_count
        FROM order_items oi1
        JOIN order_items oi2
          ON oi1.order_id = oi2.order_id
         AND oi1.product_id < oi2.product_id
        JOIN orders o ON o.id = oi1.order_id
        WHERE o.business_profile_id = :profile_id
        GROUP BY oi1.product_id, oi2.product_id
        HAVING COUNT(*) >= 2
        ORDER BY pair_count DESC
        LIMIT :limit
        """
    )
    pair_result = await db.execute(pair_sql, {"limit": top_n * 2, "profile_id": profile_id})
    raw_pairs = pair_result.fetchall()  # [(pid1, pid2, pair_count), ...]

    basket_recommendations: list[BundleRecommendation] = []
    basket_pid_pairs: set[tuple[int, int]] = set()

    if raw_pairs:
        # Collect all product IDs we need
        all_pids: set[int] = set()
        for row in raw_pairs:
            all_pids.add(int(row[0]))
            all_pids.add(int(row[1]))

        # Fetch individual purchase counts for confidence calculation
        # Scoped to this profile via join to orders.
        pid_list = list(all_pids)
        single_result = await db.execute(
            text(
                f"SELECT oi.product_id, COUNT(*) AS cnt "
                f"FROM order_items oi "
                f"JOIN orders o ON o.id = oi.order_id "
                f"WHERE oi.product_id IN ({','.join(str(p) for p in pid_list)}) "
                f"AND o.business_profile_id = :profile_id "
                f"GROUP BY oi.product_id"
            ),
            {"profile_id": profile_id},
        )
        single_counts: dict[int, int] = {int(r[0]): int(r[1]) for r in single_result.fetchall()}

        # Load product rows — scoped to profile
        products_result = await db.execute(
            select(Product).where(
                Product.id.in_(pid_list),
                Product.business_profile_id == profile_id,
            )
        )
        products_map: dict[int, Product] = {
            int(p.id): p for p in products_result.scalars().all()
        }

        for row in raw_pairs:
            pid1, pid2, pair_count = int(row[0]), int(row[1]), int(row[2])
            p1 = products_map.get(pid1)
            p2 = products_map.get(pid2)
            if p1 is None or p2 is None:
                continue

            cnt1 = single_counts.get(pid1, pair_count)
            cnt2 = single_counts.get(pid2, pair_count)
            denom = min(cnt1, cnt2)
            confidence = round(pair_count / denom, 3) if denom > 0 else 0.0

            avg_value = int(p1.price_cents) + int(p2.price_cents)

            basket_recommendations.append(
                BundleRecommendation(
                    products=[_make_summary(p1), _make_summary(p2)],
                    confidence=confidence,
                    source="basket",
                    co_purchase_count=pair_count,
                    avg_bundle_value_cents=avg_value,
                    suggested_discount_pct=_discount_pct(confidence),
                )
            )
            basket_pid_pairs.add((pid1, pid2))

    basket_pairs_found = len(basket_recommendations)

    # -----------------------------------------------------------------------
    # Step 2: Categorical Jaccard fallback
    # -----------------------------------------------------------------------
    categorical_recommendations: list[BundleRecommendation] = []
    categorical_pairs_used = 0

    if basket_pairs_found < top_n:
        needed = top_n - basket_pairs_found

        # Fetch all active products with category and tags — scoped to profile
        all_products_result = await db.execute(
            select(Product).where(
                Product.is_active.is_(True),
                Product.business_profile_id == profile_id,
            ).order_by(Product.id)
        )
        all_products = list(all_products_result.scalars().all())

        # Group by category
        by_category: dict[str, list[Product]] = {}
        for p in all_products:
            cat = p.category or "_unknown"
            by_category.setdefault(cat, []).append(p)

        # Generate candidate pairs within each category
        candidate_pairs: list[tuple[float, Product, Product]] = []
        for cat_products in by_category.values():
            if len(cat_products) < 2:
                continue
            for i in range(len(cat_products)):
                for j in range(i + 1, len(cat_products)):
                    pa = cat_products[i]
                    pb = cat_products[j]
                    pid_a = int(pa.id)
                    pid_b = int(pb.id)
                    # Skip if already covered by basket analysis
                    pair_key = (min(pid_a, pid_b), max(pid_a, pid_b))
                    if pair_key in basket_pid_pairs:
                        continue
                    jac = _jaccard_similarity(pa.tags, pb.tags)
                    if jac > 0:
                        candidate_pairs.append((jac, pa, pb))

        # Sort by Jaccard DESC, take what we need
        candidate_pairs.sort(key=lambda x: x[0], reverse=True)
        for jac, pa, pb in candidate_pairs[:needed]:
            confidence = round(jac * 0.5, 3)  # max 0.5 for categorical
            avg_value = int(pa.price_cents) + int(pb.price_cents)
            categorical_recommendations.append(
                BundleRecommendation(
                    products=[_make_summary(pa), _make_summary(pb)],
                    confidence=confidence,
                    source="categorical",
                    co_purchase_count=0,
                    avg_bundle_value_cents=avg_value,
                    suggested_discount_pct=_discount_pct(confidence),
                )
            )

        categorical_pairs_used = len(categorical_recommendations)

    # -----------------------------------------------------------------------
    # Step 3: Merge, sort by confidence DESC, take top_n
    # -----------------------------------------------------------------------
    all_recs = basket_recommendations + categorical_recommendations
    all_recs.sort(key=lambda r: r.confidence, reverse=True)
    result = all_recs[:top_n]

    log.info(
        "bundle_engine.computed",
        basket_pairs_found=basket_pairs_found,
        categorical_pairs_used=categorical_pairs_used,
        total_returned=len(result),
    )

    return BundleRecommendationList(
        items=result,
        basket_pairs_found=basket_pairs_found,
        categorical_pairs_used=categorical_pairs_used,
    )
