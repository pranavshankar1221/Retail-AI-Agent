from crewai import Task
from app.agents.inventory_agents import RetailPilotAgents
from app.schemas.invoice import InvoiceMetadataSchema, OCRResultSchema
from app.schemas.matching import ProductMatchListSchema
from app.schemas.validation import ValidationReportSchema
from app.schemas.inventory import InventoryUpdateRequestSchema
from app.schemas.summary import SummaryReportSchema, CalendarEventSchema
from app.utils.logger import logger


class RetailPilotTasks:
    """
    Factory for CrewAI tasks with strict output_pydantic validation.
    """

    def __init__(self, agents: RetailPilotAgents):
        self.agents = agents

    def metadata_extraction_task(self) -> Task:
        """Task 1: Extract header metadata from supplier invoice."""
        return Task(
            description=(
                "Parse the supplier invoice header and extract the following metadata:\n"
                "- Supplier Name\n"
                "- Invoice Number\n"
                "- Invoice Date\n"
                "- GST / Tax Number\n"
                "- Total Invoice Amount\n"
                "Ensure date is properly formatted (YYYY-MM-DD)."
            ),
            expected_output="Structured Pydantic InvoiceMetadataSchema containing all invoice header fields.",
            agent=self.agents.invoice_metadata_agent(),
            output_pydantic=InvoiceMetadataSchema,
        )

    def ocr_line_item_task(self) -> Task:
        """Task 2: Extract line item products from invoice."""
        return Task(
            description=(
                "Scan every single product line item on the invoice. Extract:\n"
                "- Product Name\n"
                "- Purchased Quantity\n"
                "- Unit of measurement (PCS, KG, L, BOX)\n"
                "- Unit Purchase Price\n"
                "- Tax\n"
                "- Maximum Retail Price (MRP)\n"
                "- Line Total Amount"
            ),
            expected_output="Structured Pydantic OCRResultSchema with complete list of extracted line items.",
            agent=self.agents.ocr_agent(),
            output_pydantic=OCRResultSchema,
        )

    def product_matching_task(self) -> Task:
        """Task 3: Match extracted products with database catalog using pgvector & fuzzy search."""
        return Task(
            description=(
                "Compare each extracted line item product against the database product catalog.\n"
                "Use exact matching, RapidFuzz string ratio matching, and pgvector 768-dimensional "
                "cosine similarity search to find the best candidate in the inventory database.\n"
                "Assign match_type (EXACT, FUZZY, SEMANTIC, UNMATCHED) and confidence_score (0.0 to 1.0)."
            ),
            expected_output="Structured Pydantic ProductMatchListSchema containing match results for all products.",
            agent=self.agents.product_matching_agent(),
            output_pydantic=ProductMatchListSchema,
        )

    def validation_task(self) -> Task:
        """Task 4: Audit matches for duplicates, unknown items, and discrepancies."""
        return Task(
            description=(
                "Audit the matched products for errors and anomalies:\n"
                "1. Flag duplicate line items within the same invoice.\n"
                "2. Identify unknown products not present in database.\n"
                "3. Detect quantity or unit price discrepancies.\n"
                "4. Check for invalid SKUs or missing required fields.\n"
                "5. Flag low confidence matches (< settings.SIMILARITY_THRESHOLD).\n"
                "Produce a final ValidationReportSchema."
            ),
            expected_output="Structured Pydantic ValidationReportSchema summarizing validity, issues, and counts.",
            agent=self.agents.validation_agent(),
            output_pydantic=ValidationReportSchema,
        )

    def inventory_update_prep_task(self) -> Task:
        """Task 5: Prepare structured inventory update request payload."""
        return Task(
            description=(
                "Convert matched products and validation audit findings into a clean, "
                "structured InventoryUpdateRequestSchema payload.\n"
                "Do NOT perform database updates directly. This payload will be submitted "
                "to human management for explicit approval."
            ),
            expected_output="Structured Pydantic InventoryUpdateRequestSchema ready for human approval.",
            agent=self.agents.inventory_update_agent(),
            output_pydantic=InventoryUpdateRequestSchema,
        )

    def summary_task(self) -> Task:
        """Task 6: Generate executive Markdown summary report."""
        return Task(
            description=(
                "Synthesize all invoice processing results into an executive Markdown report.\n"
                "Detail total products processed, duplicates flagged, unknown products to create, "
                "validation errors, total invoice payable amount, and explicit readiness status."
            ),
            expected_output="Structured Pydantic SummaryReportSchema with full markdown executive summary text.",
            agent=self.agents.summary_agent(),
            output_pydantic=SummaryReportSchema,
        )

    def calendar_audit_event_task(self) -> Task:
        """Task 7: Create a Google Calendar audit event recording the inventory arrival."""
        return Task(
            description=(
                "Create a Google Calendar audit timeline event to record the inventory arrival transaction.\n"
                "Use the CreateInventoryAuditEvent tool with the following parameters:\n"
                "- supplier_name: Name of the supplier from the invoice metadata\n"
                "- invoice_number: Invoice number from the processed invoice\n"
                "- received_date: Date inventory was received (from invoice date)\n"
                "- number_of_products: Number of unique product line items processed\n"
                "- additional_notes: Include summary of validation results and manager comments\n"
                "This creates a permanent audit trail entry on Google Calendar for tracking purposes."
            ),
            expected_output="Structured Pydantic CalendarEventSchema with event details.",
            agent=self.agents.summary_agent(),
            output_pydantic=CalendarEventSchema,
        )

