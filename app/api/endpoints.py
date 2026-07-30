import uuid
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Depends, status, BackgroundTasks, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.config import settings
from app.database.session import get_async_session
from app.graph.workflow import compiled_retailpilot_graph
from app.graph.state import RetailPilotStatePydantic
from app.schemas.api import (
    APIResponse,
    ProcessInvoiceRequestPayload,
    ApprovalDecisionPayload,
)
from app.models.inventory import Product, Inventory, AuditLog
from app.utils.logger import logger

router = APIRouter(prefix="/api/v1", tags=["RetailPilot AI - Invoice & Inventory Operations"])

# In-memory registry of active workflow thread IDs
active_threads_registry: Dict[str, Dict[str, Any]] = {}


@router.get("/debug/init-db")
async def debug_init_db():
    from app.database.session import init_db
    try:
        await init_db()
        return {"success": True, "message": "Database tables initialized successfully!"}
    except Exception as e:
        return {"success": False, "error": str(e)}


@router.post(
    "/invoices/process",
    response_model=APIResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Trigger Autonomous Invoice Processing Workflow"
)
async def process_invoice(payload: ProcessInvoiceRequestPayload):
    """
    Triggers the LangGraph autonomous processing workflow for a newly detected or uploaded invoice.
    Pauses at the Human-in-the-Loop approval breakpoint before any database update occurs.
    """
    thread_id = f"thread-{uuid.uuid4().hex[:10]}"
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "invoice_file_path": payload.file_path,
        "workflow_status": "DETECTED",
        "retry_count": 0,
        "max_retries": 3,
        "error_logs": []
    }

    logger.info(f"[API] Triggering invoice workflow thread '{thread_id}' (file: {payload.file_path})")

    try:
        # Run graph until Human-in-the-Loop breakpoint (interrupt_before=["apply_postgres_mcp"])
        current_state = await compiled_retailpilot_graph.ainvoke(initial_state, config=config)

        active_threads_registry[thread_id] = {
            "thread_id": thread_id,
            "status": current_state.get("workflow_status", "WAITING_FOR_APPROVAL"),
            "invoice_number": current_state.get("invoice_metadata", {}).get("invoice_number"),
            "supplier_name": current_state.get("invoice_metadata", {}).get("supplier_name"),
            "summary": current_state.get("summary_report")
        }

        return APIResponse(
            success=True,
            message="Invoice processing completed up to Human Approval breakpoint.",
            data={
                "thread_id": thread_id,
                "workflow_status": current_state.get("workflow_status"),
                "invoice_metadata": current_state.get("invoice_metadata"),
                "validation_report": current_state.get("validation_report"),
                "summary_report": current_state.get("summary_report"),
                "requires_approval": True
            }
        )
    except Exception as e:
        logger.error(f"[API] Workflow processing failed for thread '{thread_id}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Invoice processing error: {str(e)}"
        )


@router.post(
    "/invoices/upload",
    response_model=APIResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Upload Invoice File and Trigger Processing"
)
async def upload_invoice(file: UploadFile = File(...)):
    """
    Method 1: Ingestion via Direct File Upload (Drag & Drop).
    Saves uploaded file to temp_downloads/ and triggers the LangGraph autonomous pipeline.
    """
    try:
        temp_dir = settings.DOWNLOAD_DIR
        temp_dir.mkdir(parents=True, exist_ok=True)
        file_path = temp_dir / file.filename

        contents = await file.read()
        file_path.write_bytes(contents)

        logger.info(f"[API] File uploaded successfully: {file_path.absolute()}")

        # Delegate to process_invoice logic
        payload = ProcessInvoiceRequestPayload(file_path=str(file_path.absolute()))
        return await process_invoice(payload)
    except Exception as e:
        logger.error(f"[API] Upload invoice error: {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to process uploaded file: {str(e)}"
        )
@router.post(
    "/invoices/approve/{thread_id}",
    response_model=APIResponse,
    summary="Grant or Reject Human-in-the-Loop Approval"
)
async def approve_or_reject_invoice(
    thread_id: str,
    decision: ApprovalDecisionPayload
):
    """
    Store Manager Human-in-the-Loop approval endpoint.
    If approved=True, resumes LangGraph execution to commit transactional PostgreSQL updates,
    create Google Calendar audit events, and dispatch operational notifications.
    """
    config = {"configurable": {"thread_id": thread_id}}
    logger.info(f"[API] Received manager decision for thread '{thread_id}': approved={decision.approved}")

    # Check graph state
    graph_state = compiled_retailpilot_graph.get_state(config)
    if not graph_state.values:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active workflow found for thread ID '{thread_id}'."
        )

    approval_status_str = "APPROVED" if decision.approved else "REJECTED"

    # Update state values for resume
    update_dict = {
        "approval_status": approval_status_str,
        "human_comments": decision.comments,
        "manager_override_quantities": decision.adjusted_quantities
    }
    compiled_retailpilot_graph.update_state(config, update_dict)

    if not decision.approved:
        active_threads_registry[thread_id]["status"] = "REJECTED"
        return APIResponse(
            success=True,
            message=f"Invoice processing rejected by store manager for thread '{thread_id}'.",
            data={"thread_id": thread_id, "approval_status": "REJECTED"}
        )

    # Resume graph execution post-breakpoint
    try:
        final_state = await compiled_retailpilot_graph.ainvoke(None, config=config)

        active_threads_registry[thread_id]["status"] = final_state.get("workflow_status", "COMPLETED")

        return APIResponse(
            success=True,
            message="Inventory updated successfully! FastMCP transactions and Calendar audit events created.",
            data={
                "thread_id": thread_id,
                "workflow_status": final_state.get("workflow_status"),
                "postgres_update_result": final_state.get("postgres_update_result"),
                "calendar_event": final_state.get("calendar_event"),
                "notification": final_state.get("notification")
            }
        )
    except Exception as e:
        logger.error(f"[API] Error during post-approval commit for thread '{thread_id}': {e}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Post-approval database commit error: {str(e)}"
        )


@router.get(
    "/invoices/pending",
    response_model=APIResponse,
    summary="List Pending Invoices Awaiting Manager Approval"
)
async def list_pending_approvals():
    """Returns a list of all active invoice processing runs holding for manager approval."""
    pending = [v for v in active_threads_registry.values() if v.get("status") == "WAITING_FOR_APPROVAL"]
    return APIResponse(
        success=True,
        message=f"Found {len(pending)} pending invoice approvals.",
        data={"pending_approvals": pending, "total_count": len(pending)}
    )


@router.get(
    "/invoices/state/{thread_id}",
    response_model=APIResponse,
    summary="Query Workflow State for Thread ID"
)
async def get_workflow_state(thread_id: str):
    """Retrieves full LangGraph execution state for a given thread ID."""
    config = {"configurable": {"thread_id": thread_id}}
    graph_state = compiled_retailpilot_graph.get_state(config)
    if not graph_state.values:
        raise HTTPException(status_code=404, detail=f"Thread '{thread_id}' not found.")
    return APIResponse(
        success=True,
        message="Workflow state retrieved successfully.",
        data={"thread_id": thread_id, "state": graph_state.values}
    )


@router.get(
    "/products",
    response_model=APIResponse,
    summary="List Store Catalog Products and Inventory Levels"
)
async def list_products(session: AsyncSession = Depends(get_async_session)):
    """Queries product catalog and current stock levels from PostgreSQL."""
    stmt = select(Product).options(
        selectinload(Product.inventory),
        selectinload(Product.purchases)
    )
    result = await session.execute(stmt)
    products = result.scalars().all()

    items = []
    for p in products:
        stock = p.inventory.stock_quantity if p.inventory else 0.0
        suppliers = list(set(ph.supplier_name for ph in p.purchases if ph.supplier_name))
        primary_supplier = suppliers[0] if suppliers else "Unknown Company"
        items.append({
            "id": p.id,
            "sku": p.sku,
            "name": p.name,
            "category": p.category or "General",
            "company": primary_supplier,
            "unit": p.unit,
            "unit_price": p.unit_price,
            "mrp": p.mrp,
            "current_stock": stock,
            "has_vector_embedding": p.embedding is not None
        })

    return APIResponse(
        success=True,
        message=f"Retrieved {len(items)} catalog products.",
        data={"products": items, "total_count": len(items)}
    )


@router.delete(
    "/products/{product_id}",
    response_model=APIResponse,
    summary="Delete a Product from Catalog and Database"
)
async def delete_product(
    product_id: int,
    session: AsyncSession = Depends(get_async_session)
):
    """Deletes a product and its associated inventory/history records from PostgreSQL."""
    from app.models.inventory import StockHistory, PurchaseHistory
    from sqlalchemy import delete

    stmt = select(Product).where(Product.id == product_id)
    res = await session.execute(stmt)
    product = res.scalars().first()

    if not product:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Product with ID {product_id} not found."
        )

    await session.execute(delete(StockHistory).where(StockHistory.product_id == product_id))
    await session.execute(delete(PurchaseHistory).where(PurchaseHistory.product_id == product_id))
    await session.execute(delete(Inventory).where(Inventory.product_id == product_id))
    await session.execute(delete(Product).where(Product.id == product_id))
    await session.commit()

    logger.info(f"[API] Product ID {product_id} ({product.name}) deleted from database.")

    return APIResponse(
        success=True,
        message=f"Product '{product.name}' (ID: {product_id}) successfully deleted from database.",
        data={"product_id": product_id, "sku": product.sku}
    )



@router.get(
    "/audit-logs",
    response_model=APIResponse,
    summary="Retrieve System Transaction Audit Logs"
)
async def get_audit_logs(
    limit: int = 50,
    session: AsyncSession = Depends(get_async_session)
):
    """Fetches transactional audit logs from PostgreSQL."""
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    res = await session.execute(stmt)
    logs = res.scalars().all()

    log_data = [{
        "id": l.id,
        "event_type": l.event_type,
        "invoice_number": l.invoice_number,
        "payload": l.payload,
        "status": l.status,
        "created_at": l.created_at.isoformat()
    } for l in logs]

    return APIResponse(
        success=True,
        message=f"Retrieved {len(log_data)} audit log entries.",
        data={"audit_logs": log_data}
    )


@router.get(
    "/calendar/latest",
    response_model=APIResponse,
    summary="Retrieve Latest Google Calendar Audit Event"
)
async def get_latest_calendar_event(session: AsyncSession = Depends(get_async_session)):
    """Returns the most recent Google Calendar audit event from AuditLog."""
    stmt = select(AuditLog).where(AuditLog.event_type == "CALENDAR_AUDIT_CREATED").order_by(AuditLog.created_at.desc()).limit(1)
    res = await session.execute(stmt)
    log = res.scalars().first()

    if not log:
        # Fallback to latest general audit log
        stmt2 = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(1)
        res2 = await session.execute(stmt2)
        log = res2.scalars().first()

    if not log:
        return APIResponse(
            success=True,
            message="No calendar audit events recorded yet.",
            data={"event": None}
        )

    payload = log.payload or {}
    return APIResponse(
        success=True,
        message="Retrieved latest calendar audit event.",
        data={
            "event": {
                "id": log.id,
                "title": payload.get("event_title", f"Supplier Invoice #{log.invoice_number} Audit"),
                "invoice_number": log.invoice_number,
                "created_at": log.created_at.isoformat(),
                "status": log.status,
                "supplier": payload.get("supplier_name", "Supplier"),
                "calendar_id": settings.GOOGLE_CALENDAR_ID,
            }
        }
    )
