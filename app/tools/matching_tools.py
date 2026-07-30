from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from rapidfuzz import fuzz
import google.generativeai as genai
from app.config import settings
from app.database.session import AsyncSessionLocal
from app.models.inventory import Product
from app.schemas.matching import MatchedProductSchema, MatchType
from app.schemas.invoice import ExtractedProductSchema
from app.utils.logger import logger


async def _safe_first_product(
    session: AsyncSession,
    stmt,
    context: str = "",
) -> Optional[Product]:
    """Execute a Product query and safely handle 0, 1, or many results.

    Replaces scalar_one_or_none() to prevent MultipleResultsFound crashes
    when duplicate product records exist in the database.

    - 0 rows  → returns None (new-product workflow continues as before).
    - 1 row   → returns that product.
    - N rows  → logs a WARNING with all duplicate IDs, returns the first
                (oldest by insertion order) and continues processing.
    """
    result = await session.execute(stmt)
    rows: List[Product] = list(result.scalars().all())

    if not rows:
        return None

    if len(rows) > 1:
        duplicate_ids = [str(p.id) for p in rows]
        logger.warning(
            f"[MatchingTools] DUPLICATE PRODUCTS DETECTED{' for ' + context if context else ''}. "
            f"Found {len(rows)} rows with IDs: [{', '.join(duplicate_ids)}]. "
            f"Selecting first match (ID={rows[0].id}, SKU='{rows[0].sku}'). "
            f"Consider adding a UNIQUE constraint on product name or (supplier_id, name)."
        )

    return rows[0]


class VectorSearchTools:
    """
    Hybrid product matching tool combining pgvector semantic embedding search with
    RapidFuzz string similarity.
    """

    def __init__(self):
        if settings.GOOGLE_API_KEY.get_secret_value():
            genai.configure(api_key=settings.GOOGLE_API_KEY.get_secret_value())

    async def get_embedding(self, text: str) -> Optional[List[float]]:
        """Generates 768-dim vector embedding using Google Gemini Embedding API."""
        try:
            res = genai.embed_content(
                model=settings.EMBEDDING_MODEL,
                content=text,
                task_type="retrieval_query"
            )
            return res.get("embedding")
        except Exception as e:
            logger.warning(f"[MatchingTools] Failed to generate embedding for '{text}': {e}")
            return None

    async def match_product(self, extracted_product: ExtractedProductSchema) -> MatchedProductSchema:
        """
        Executes multi-stage matching strategy:
        1. Exact Name / SKU match (Score = 1.0, EXACT)
        2. RapidFuzz String Match (Ratio > 85%, Score = ratio/100, FUZZY)
        3. pgvector Cosine Embedding Match (Score = 1 - distance, SEMANTIC)
        Returns MatchedProductSchema with highest confidence match.
        """
        query_name = extracted_product.product_name.strip()
        logger.info(f"[MatchingTools] Matching product: '{query_name}'")

        async with AsyncSessionLocal() as session:
            # 1. Exact Match Check — uses _safe_first_product to handle duplicates
            stmt_exact = select(Product).where(Product.name.ilike(query_name))
            exact_match = await _safe_first_product(
                session, stmt_exact, context=f"exact match for '{query_name}'"
            )
            if exact_match:
                logger.info(f"[MatchingTools] Exact match found: '{exact_match.name}' (SKU: {exact_match.sku})")
                return MatchedProductSchema(
                    extracted_product=extracted_product,
                    matched_product_id=exact_match.id,
                    matched_sku=exact_match.sku,
                    matched_name=exact_match.name,
                    match_type=MatchType.EXACT,
                    confidence_score=1.0
                )

            # Fetch catalog candidates for fuzzy & vector comparison
            stmt_all = select(Product)
            res_all = await session.execute(stmt_all)
            catalog_products = res_all.scalars().all()

            best_fuzzy_product: Optional[Product] = None
            best_fuzzy_ratio: float = 0.0

            for candidate in catalog_products:
                ratio = fuzz.token_sort_ratio(query_name.lower(), candidate.name.lower())
                if ratio > best_fuzzy_ratio:
                    best_fuzzy_ratio = ratio
                    best_fuzzy_product = candidate

            if best_fuzzy_product and best_fuzzy_ratio >= 85.0:
                confidence = round(best_fuzzy_ratio / 100.0, 2)
                logger.info(f"[MatchingTools] Fuzzy match found: '{best_fuzzy_product.name}' (Ratio: {best_fuzzy_ratio}%)")
                return MatchedProductSchema(
                    extracted_product=extracted_product,
                    matched_product_id=best_fuzzy_product.id,
                    matched_sku=best_fuzzy_product.sku,
                    matched_name=best_fuzzy_product.name,
                    match_type=MatchType.FUZZY,
                    confidence_score=confidence
                )

            # 3. Vector Embedding Cosine Distance Match (pgvector)
            query_embedding = await self.get_embedding(query_name)
            if query_embedding:
                try:
                    stmt_vec = (
                        select(Product, Product.embedding.cosine_distance(query_embedding).label("distance"))
                        .where(Product.embedding.isnot(None))
                        .order_by("distance")
                        .limit(1)
                    )
                    res_vec = await session.execute(stmt_vec)
                    row = res_vec.first()
                    if row:
                        vector_product, distance = row
                        similarity_score = round(1.0 - float(distance), 2)
                        if similarity_score >= settings.SIMILARITY_THRESHOLD:
                            logger.info(f"[MatchingTools] Semantic match found: '{vector_product.name}' (Score: {similarity_score})")
                            return MatchedProductSchema(
                                extracted_product=extracted_product,
                                matched_product_id=vector_product.id,
                                matched_sku=vector_product.sku,
                                matched_name=vector_product.name,
                                match_type=MatchType.SEMANTIC,
                                confidence_score=similarity_score
                            )
                except Exception as e:
                    logger.warning(f"[MatchingTools] pgvector query error: {e}")

        # Fallback if no match meets threshold
        logger.info(f"[MatchingTools] Product unmatched: '{query_name}'")
        return MatchedProductSchema(
            extracted_product=extracted_product,
            matched_product_id=None,
            matched_sku=None,
            matched_name=None,
            match_type=MatchType.UNMATCHED,
            confidence_score=0.0
        )
