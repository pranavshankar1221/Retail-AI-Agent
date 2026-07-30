from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from mcp.server.fastmcp import FastMCP
from app.database.session import AsyncSessionLocal
from app.models.inventory import Product, Inventory, PurchaseHistory, StockHistory, AuditLog
from app.utils.logger import logger


async def _safe_first_product(
    session: AsyncSession,
    stmt,
    context: str = "",
) -> Optional[Product]:
    """Execute a Product query safely, handling 0, 1, or many results.

    Prevents sqlalchemy.exc.MultipleResultsFound crashes when duplicate
    product records exist. Logs a WARNING with all duplicate IDs.
    """
    result = await session.execute(stmt)
    rows: List[Product] = list(result.scalars().all())
    if not rows:
        return None
    if len(rows) > 1:
        duplicate_ids = [str(p.id) for p in rows]
        logger.warning(
            f"[Postgres] DUPLICATE PRODUCTS DETECTED{' for ' + context if context else ''}. "
            f"Found {len(rows)} rows: IDs=[{', '.join(duplicate_ids)}]. "
            f"Using first (ID={rows[0].id}, SKU='{rows[0].sku}'). "
            "Recommendation: add a UNIQUE constraint on products.name "
            "(or supplier_id + name for supplier-scoped catalogs)."
        )
    return rows[0]

# Initialize FastMCP Server for PostgreSQL
postgres_mcp = FastMCP("PostgreSQLMCP")


# ---------------------------------------------------------------------------
# Core business logic — callable directly WITHOUT a running MCP HTTP server
# ---------------------------------------------------------------------------

async def _run_transactional_inventory_update(
    invoice_number: str,
    supplier_name: str,
    items_to_update: List[Dict[str, Any]],
    execution_metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Core implementation of the atomic inventory update transaction.
    Called directly from LangGraph nodes (in-process) or via the FastMCP wrapper below.
    """
    logger.info(f"[Postgres] Beginning atomic transaction for invoice: {invoice_number}")

    async with AsyncSessionLocal() as session:
        async with session.begin():  # Atomic SQL transaction block
            try:
                # Prevent duplicate processing of the same invoice_number
                existing_stmt = select(PurchaseHistory).where(PurchaseHistory.invoice_number == invoice_number)
                existing_res = await session.execute(existing_stmt)
                if existing_res.scalars().first() is not None:
                    logger.warning(f"[Postgres] Invoice '{invoice_number}' already processed. Skipping duplicate write.")
                    return {
                        "status": "ALREADY_PROCESSED",
                        "invoice_number": invoice_number,
                        "updated_products_count": 0,
                        "items": []
                    }

                updated_items_summary = []

                for item in items_to_update:
                    product_id = item.get("product_id")
                    sku = item.get("sku")
                    product_name = item.get("product_name")
                    quantity_to_add = float(item.get("quantity_to_add", 0.0))
                    unit = item.get("unit", "PCS")
                    unit_price = float(item.get("unit_price", 0.0))
                    mrp = float(item.get("mrp", 0.0))
                    total_amount = float(item.get("total_amount", 0.0))

                    db_product = None

                    # 1. Resolve product by ID, SKU, or Name
                    #    _safe_first_product() tolerates duplicate rows and logs warnings.
                    if product_id:
                        stmt = select(Product).where(Product.id == product_id)
                        db_product = await _safe_first_product(
                            session, stmt, context=f"product_id={product_id}"
                        )

                    if not db_product and sku:
                        stmt = select(Product).where(Product.sku == sku)
                        db_product = await _safe_first_product(
                            session, stmt, context=f"sku='{sku}'"
                        )

                    if not db_product and product_name:
                        stmt = select(Product).where(Product.name == product_name)
                        db_product = await _safe_first_product(
                            session, stmt, context=f"name='{product_name}'"
                        )

                    # 2. Pre-insert duplicate check: before creating a new product,
                    #    do a case-insensitive name search. This prevents inserting a
                    #    second copy when the name differs only in case or whitespace.
                    if not db_product and product_name:
                        stmt_ilike = select(Product).where(Product.name.ilike(product_name.strip()))
                        db_product = await _safe_first_product(
                            session, stmt_ilike,
                            context=f"pre-insert ilike check for '{product_name}'"
                        )
                        if db_product:
                            logger.info(
                                f"[Postgres] Matched existing product by case-insensitive name: "
                                f"'{db_product.name}' (ID={db_product.id}). Skipping insert."
                            )

                    # Create new Product only if truly not found
                    if not db_product:
                        generated_sku = sku or f"SKU-{int(datetime.utcnow().timestamp())}-{hash(product_name) % 10000}"
                        db_product = Product(
                            sku=generated_sku,
                            name=product_name,
                            unit=unit,
                            unit_price=unit_price,
                            mrp=mrp
                        )
                        session.add(db_product)
                        await session.flush()
                        logger.info(f"[Postgres] Created product: '{db_product.name}' (ID: {db_product.id}, SKU: {db_product.sku})")

                    # 2. Upsert Inventory
                    stmt_inv = select(Inventory).where(Inventory.product_id == db_product.id)
                    res_inv = await session.execute(stmt_inv)
                    inventory_record = res_inv.scalar_one_or_none()

                    if not inventory_record:
                        inventory_record = Inventory(
                            product_id=db_product.id,
                            stock_quantity=quantity_to_add,
                            reorder_level=10.0
                        )
                        session.add(inventory_record)
                    else:
                        inventory_record.stock_quantity += quantity_to_add

                    # 3. Add PurchaseHistory
                    purchase_entry = PurchaseHistory(
                        invoice_number=invoice_number,
                        supplier_name=supplier_name,
                        product_id=db_product.id,
                        quantity=quantity_to_add,
                        unit_price=unit_price,
                        total_amount=total_amount
                    )
                    session.add(purchase_entry)

                    # 4. Add StockHistory
                    stock_entry = StockHistory(
                        product_id=db_product.id,
                        quantity_change=quantity_to_add,
                        transaction_type="INVOICE_UPDATE",
                        reference_invoice=invoice_number
                    )
                    session.add(stock_entry)

                    updated_items_summary.append({
                        "product_id": db_product.id,
                        "sku": db_product.sku,
                        "name": db_product.name,
                        "added_quantity": quantity_to_add,
                        "new_total_stock": inventory_record.stock_quantity
                    })

                # 5. Add AuditLog Entry
                audit_entry = AuditLog(
                    event_type="INVENTORY_TRANSACTIONAL_UPDATE",
                    invoice_number=invoice_number,
                    payload={
                        "supplier": supplier_name,
                        "updated_items": updated_items_summary,
                        "execution_metadata": execution_metadata or {}
                    },
                    status="SUCCESS"
                )
                session.add(audit_entry)

                logger.info(f"[Postgres] Transaction committed for invoice: {invoice_number}")
                return {
                    "status": "SUCCESS",
                    "invoice_number": invoice_number,
                    "updated_products_count": len(updated_items_summary),
                    "items": updated_items_summary
                }

            except Exception as e:
                logger.error(f"[Postgres] Transaction failed for invoice '{invoice_number}'. Rolling back! Error: {e}", exc_info=True)
                raise e


# ---------------------------------------------------------------------------
# FastMCP Tool wrapper — only used when the MCP HTTP server is running
# ---------------------------------------------------------------------------

@postgres_mcp.tool()
async def execute_transactional_inventory_update(
    invoice_number: str,
    supplier_name: str,
    items_to_update: List[Dict[str, Any]],
    execution_metadata: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    FastMCP Tool: Executes an atomic, ACID-compliant database transaction across
    Inventory, PurchaseHistory, StockHistory, and AuditLog tables.
    Rolls back automatically if any exception occurs.
    """
    return await _run_transactional_inventory_update(
        invoice_number=invoice_number,
        supplier_name=supplier_name,
        items_to_update=items_to_update,
        execution_metadata=execution_metadata,
    )
