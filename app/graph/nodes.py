from pathlib import Path
from typing import Dict, Any
from app.graph.state import RetailPilotState
from app.mcp.drive_mcp import fetch_latest_invoice, download_invoice
from app.mcp.postgres_mcp import _run_transactional_inventory_update
from app.tools.calendar_tools import CalendarTools
from app.crew.crew import InventoryProcessingCrew
from app.tools.notification_tools import NotificationTools
from app.config import settings
from app.utils.logger import logger



# Node 1: Detect & Download Latest Invoice
async def detect_and_download_invoice_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 1: Monitoring service node. Detects and downloads the latest supplier invoice file.
    """
    logger.info("[LangGraph Node 1] Detecting latest supplier invoice...")
    try:
        if state.get("invoice_file_path"):
            file_path = Path(state["invoice_file_path"])
        else:
            latest_meta = await fetch_latest_invoice()
            downloaded_str = await download_invoice(latest_meta.get("id", latest_meta.get("name")))
            file_path = Path(downloaded_str)

        logger.info(f"[LangGraph Node 1] Invoice file ready: {file_path}")
        return {
            "invoice_file_path": str(file_path.absolute()),
            "invoice_file_name": file_path.name,
            "workflow_status": "DETECTED",
            "retry_count": state.get("retry_count", 0),
            "max_retries": 3,
            "error_logs": state.get("error_logs", [])
        }
    except Exception as e:
        logger.error(f"[LangGraph Node 1] Failed to detect or download invoice: {e}")
        return {
            "last_error": str(e),
            "workflow_status": "FAILED",
            "error_logs": state.get("error_logs", []) + [f"Node 1 Error: {str(e)}"]
        }


# Node 2: Execute CrewAI Multi-Agent Reasoning Pipeline
async def execute_crew_processing_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 2: Supervisor hands off invoice to CrewAI sequential multi-agent reasoning pipeline.
    Runs Metadata Extractor, OCR, Product Matcher (pgvector), Validation, and Summary agents.
    """
    file_path_str = state.get("invoice_file_path")
    logger.info(f"[LangGraph Node 2] Executing CrewAI processing for: {file_path_str}")
    try:
        file_path = Path(file_path_str)
        use_mock_ocr = state.get("use_mock_ocr", False)
        crew_runner = InventoryProcessingCrew()
        crew_outputs = await crew_runner.run(file_path, use_mock_ocr=use_mock_ocr)

        return {
            "invoice_metadata": crew_outputs["invoice_metadata"].model_dump(),
            "extracted_products": [p.model_dump() for p in crew_outputs["extracted_products"]],
            "matched_products": crew_outputs["matched_products"].model_dump(),
            "validation_report": crew_outputs["validation_report"].model_dump(),
            "inventory_updates": crew_outputs["inventory_updates"].model_dump(),
            "summary_report": crew_outputs["summary_report"].model_dump(),
            "approval_status": "PENDING",
            "workflow_status": "WAITING_FOR_APPROVAL"
        }
    except Exception as e:
        logger.error(f"[LangGraph Node 2] CrewAI processing error: {e}")
        return {
            "last_error": str(e),
            "workflow_status": "FAILED",
            "error_logs": state.get("error_logs", []) + [f"Node 2 Error: {str(e)}"]
        }


# Node 3: Human-in-the-Loop Approval Checkpoint Node
async def human_approval_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 3: Human-in-the-Loop breakpoint.
    Holds execution until store manager reviews validation report and grants explicit approval.
    """
    status = state.get("approval_status", "PENDING")
    logger.info(f"[LangGraph Node 3] Human Approval Node triggered. Current Status: {status}")

    if status == "APPROVED":
        return {"workflow_status": "APPROVED"}
    elif status == "REJECTED":
        return {"workflow_status": "REJECTED"}
    else:
        return {"workflow_status": "WAITING_FOR_APPROVAL"}


# Node 4: Transactional PostgreSQL MCP Update Node
async def apply_inventory_updates_mcp_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 4: Executes atomic PostgreSQL database transaction via FastMCP tool upon Human Approval.
    Updates Inventory, PurchaseHistory, StockHistory, and AuditLog with automatic rollback on error.
    """
    logger.info("[LangGraph Node 4] Executing FastMCP transactional PostgreSQL inventory update...")
    try:
        updates_dict = state.get("inventory_updates", {})
        invoice_number = updates_dict.get("invoice_number", "UNKNOWN")
        supplier_name = updates_dict.get("supplier_name", "UNKNOWN")
        items = updates_dict.get("items_to_update", [])

        # Apply manager quantity overrides if provided
        overrides = state.get("manager_override_quantities", {})
        if overrides:
            for item in items:
                p_name = item.get("product_name")
                if p_name in overrides:
                    item["quantity_to_add"] = overrides[p_name]

        res = await _run_transactional_inventory_update(
            invoice_number=invoice_number,
            supplier_name=supplier_name,
            items_to_update=items,
            execution_metadata={"approved_by": "store_manager"}
        )

        logger.info(f"[LangGraph Node 4] FastMCP database transaction succeeded for invoice #{invoice_number}")
        return {
            "postgres_update_result": res,
            "workflow_status": "COMMITTING"
        }
    except Exception as e:
        logger.error(f"[LangGraph Node 4] FastMCP Postgres Transaction failed: {e}")
        return {
            "last_error": str(e),
            "workflow_status": "FAILED",
            "error_logs": state.get("error_logs", []) + [f"Node 4 FastMCP Error: {str(e)}"]
        }


# Node 5: Google Calendar Audit Event FastMCP Node
async def create_calendar_event_mcp_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 5: Creates an audit timeline entry on Google Calendar via FastMCP tool.
    Uses the CalendarTools abstraction (direct in-process call by default).
    """
    logger.info("[LangGraph Node 5] Creating Google Calendar audit event via CalendarTools...")
    try:
        metadata = state.get("invoice_metadata", {})
        updates = state.get("inventory_updates", {})
        
        supplier = metadata.get("supplier_name", "Unknown Supplier")
        inv_num = metadata.get("invoice_number", "UNKNOWN")
        inv_date = metadata.get("invoice_date", "2026-07-25")
        prod_count = len(updates.get("items_to_update", []))

        evt = await CalendarTools.create_audit_event(
            supplier_name=supplier,
            invoice_number=inv_num,
            received_date=inv_date,
            number_of_products=prod_count,
            additional_notes=state.get("human_comments")
        )

        logger.info(f"[LangGraph Node 5] CalendarTools audit event created: {evt.get('event_title')}")
        return {"calendar_event": evt}
    except Exception as e:
        logger.warning(f"[LangGraph Node 5] Calendar event creation failed ({e}). Non-critical, continuing workflow.")
        return {"calendar_event": {"status": "SKIPPED", "error": str(e)}}


# Node 6: Operational Notification Dispatch Node
async def send_notification_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 6: Formats and dispatches operational notification detailing updated inventory items.
    Uses postgres_update_result to reflect actual database changes and handle duplicate invoices.
    """
    logger.info("[LangGraph Node 6] Generating operational notification...")
    try:
        metadata = state.get("invoice_metadata", {})
        val_rep = state.get("validation_report", {})
        pg_res = state.get("postgres_update_result", {})
        
        inv_num = metadata.get("invoice_number") or pg_res.get("invoice_number", "UNKNOWN")
        unknown_count = val_rep.get("unknown_product_count", 0)
        dup_count = val_rep.get("duplicate_count", 0)

        status = pg_res.get("status", "SUCCESS")
        is_already_processed = (status == "ALREADY_PROCESSED")

        # Must use postgres_update_result.updated_products_count
        products_added_count = pg_res.get("updated_products_count", 0)

        notifier = NotificationTools()
        notification = notifier.generate_inventory_updated_notification(
            invoice_number=inv_num,
            products_added_count=products_added_count,
            unknown_products_count=unknown_count,
            duplicates_count=dup_count,
            is_already_processed=is_already_processed,
            reason="Duplicate invoice detected." if is_already_processed else ""
        )

        return {
            "notification": notification.model_dump(),
            "workflow_status": "COMPLETED"
        }
    except Exception as e:
        logger.error(f"[LangGraph Node 6] Notification dispatch error: {e}")
        return {"workflow_status": "COMPLETED", "last_error": str(e)}



# Node 7: Supervisor Retry & Failure Handling Node
async def handle_failure_or_retry_node(state: RetailPilotState) -> Dict[str, Any]:
    """
    Node 7: Fault recovery node. Evaluates whether a failed node execution can be retried.
    """
    retries = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 3)
    last_err = state.get("last_error", "Unknown Error")

    logger.warning(f"[LangGraph Node 7] Failure recovery triggered. Current retries: {retries}/{max_retries}. Error: {last_err}")

    if retries < max_retries:
        new_retry = retries + 1
        logger.info(f"[LangGraph Node 7] Retrying workflow run (Attempt {new_retry}/{max_retries})...")
        return {
            "retry_count": new_retry,
            "workflow_status": "RETRYING"
        }
    else:
        logger.error("[LangGraph Node 7] Exceeded maximum retries. Marking workflow as FAILED.")
        return {
            "workflow_status": "FAILED"
        }
