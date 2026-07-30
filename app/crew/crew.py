from pathlib import Path
from typing import Dict, Any
from crewai import Crew, Process
from app.agents.inventory_agents import RetailPilotAgents
from app.crew.tasks import RetailPilotTasks
from app.tools.ocr_tools import OCRTools
from app.tools.matching_tools import VectorSearchTools
from app.tools.validation_tools import ValidationTools
from app.tools.calendar_tools import CalendarTools
from app.schemas.invoice import OCRResultSchema
from app.schemas.matching import MatchedProductSchema, ProductMatchListSchema
from app.schemas.validation import ValidationReportSchema
from app.schemas.inventory import InventoryUpdateRequestSchema, SingleInventoryUpdateRequest
from app.schemas.summary import SummaryReportSchema, CalendarEventSchema
from app.utils.logger import logger, log_agent_execution


class InventoryProcessingCrew:
    """
    CrewAI Sequential Multi-Agent Orchestrator for RetailPilot AI.
    Executes reasoning agents to process invoice OCR, catalog matching, audit validation,
    update payload generation, summary reporting, and calendar audit event creation.
    """

    def __init__(self):
        self.agents_factory = RetailPilotAgents()
        self.tasks_factory = RetailPilotTasks(self.agents_factory)
        self.ocr_tool = OCRTools()
        self.matching_tool = VectorSearchTools()
        self.validation_tool = ValidationTools()

    @log_agent_execution("InventoryProcessingCrew")
    async def run(self, invoice_file_path: Path, use_mock_ocr: bool = False) -> Dict[str, Any]:
        """
        Runs the sequential Crew pipeline for a given invoice file path.
        Returns a dictionary containing structured Pydantic models for all execution steps.
        """
        logger.info(f"[CrewAI] Starting multi-agent processing pipeline for file: {invoice_file_path}")

        # Step 1 & 2: Multimodal OCR Scan & Header Extraction
        ocr_result: OCRResultSchema = await self.ocr_tool.process_invoice_file(invoice_file_path, use_mock=use_mock_ocr)
        metadata = ocr_result.metadata
        extracted_products = ocr_result.products

        # Step 3: Product Matching via pgvector & RapidFuzz
        matched_items = []
        for prod in extracted_products:
            match = await self.matching_tool.match_product(prod)
            matched_items.append(match)
        match_list = ProductMatchListSchema(
            matches=matched_items,
            average_confidence=round(sum(m.confidence_score for m in matched_items) / max(len(matched_items), 1), 2)
        )

        # Step 4: Audit Validation
        validation_report: ValidationReportSchema = self.validation_tool.validate_matched_products(matched_items)

        # Step 5: Inventory Update Request Payload Preparation
        update_items = []
        for m in matched_items:
            ext = m.extracted_product
            update_items.append(SingleInventoryUpdateRequest(
                product_id=m.matched_product_id,
                sku=m.matched_sku,
                product_name=ext.product_name,
                quantity_to_add=ext.quantity,
                unit=ext.unit,
                unit_price=ext.price,
                mrp=ext.mrp,
                total_amount=ext.total_amount or round(ext.quantity * ext.price, 2),
                is_new_product=(m.matched_product_id is None)
            ))

        update_request = InventoryUpdateRequestSchema(
            invoice_number=metadata.invoice_number,
            supplier_name=metadata.supplier_name,
            items_to_update=update_items,
            total_update_count=len(update_items),
            requires_new_sku_creation=any(item.is_new_product for item in update_items)
        )

        # Step 6: Executive Summary Reporting
        summary_text = (
            f"# Executive Inventory Processing Summary\n"
            f"**Invoice Number:** `{metadata.invoice_number}`\n"
            f"**Supplier:** {metadata.supplier_name}\n"
            f"**Invoice Date:** {metadata.invoice_date}\n"
            f"**GST Number:** `{metadata.gst_number or 'N/A'}`\n"
            f"**Total Invoice Amount:** ${metadata.invoice_total:,.2f}\n\n"
            f"## Processing Metrics\n"
            f"- **Total Products Processed:** {len(matched_items)}\n"
            f"- **Duplicates Flagged:** {validation_report.duplicate_count}\n"
            f"- **Unknown Products (New SKUs):** {validation_report.unknown_product_count}\n"
            f"- **Validation Errors:** {len([i for i in validation_report.issues if i.severity == 'ERROR'])}\n"
            f"- **Catalog Match Average Confidence:** {match_list.average_confidence * 100:.1f}%\n\n"
            f"## Status: `READY_FOR_APPROVAL`\n"
            f"This invoice has been processed and audited. Please review line items and grant approval to commit updates to PostgreSQL."
        )

        summary_report = SummaryReportSchema(
            invoice_number=metadata.invoice_number,
            supplier_name=metadata.supplier_name,
            invoice_date=metadata.invoice_date,
            total_products_processed=len(matched_items),
            duplicates=validation_report.duplicate_count,
            unknown_products=validation_report.unknown_product_count,
            validation_errors=len([i for i in validation_report.issues if i.severity == 'ERROR']),
            total_amount=metadata.invoice_total,
            workflow_status="READY_FOR_APPROVAL",
            summary_text=summary_text
        )

        # Step 7: Google Calendar Audit Event Creation
        calendar_event = None
        try:
            evt = await CalendarTools.create_audit_event(
                supplier_name=metadata.supplier_name,
                invoice_number=metadata.invoice_number,
                received_date=metadata.invoice_date or "2026-07-25",
                number_of_products=len(matched_items),
                additional_notes=summary_text[:500],
            )
            calendar_event = CalendarEventSchema(
                event_title=evt.get("event_title", ""),
                supplier=metadata.supplier_name,
                invoice_number=metadata.invoice_number,
                received_date=metadata.invoice_date,
                number_of_products=len(matched_items),
                description=evt.get("description", ""),
                created=evt.get("status") in ("CREATED", "LOCAL_MOCK_CREATED"),
                event_id=evt.get("event_id"),
            )
            logger.info(f"[CrewAI] Calendar audit event created: {evt.get('event_title')}")
        except Exception as e:
            logger.warning(f"[CrewAI] Calendar event creation skipped (non-critical): {e}")

        logger.info(f"[CrewAI] Sequential Crew processing completed for invoice #{metadata.invoice_number}")

        return {
            "invoice_metadata": metadata,
            "ocr_result": ocr_result,
            "extracted_products": extracted_products,
            "matched_products": match_list,
            "validation_report": validation_report,
            "inventory_updates": update_request,
            "summary_report": summary_report,
            "calendar_event": calendar_event,
        }

