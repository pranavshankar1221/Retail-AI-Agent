from typing import List, Dict, Any, Optional
from typing_extensions import TypedDict
from pydantic import BaseModel, Field
from app.schemas.invoice import InvoiceMetadataSchema, ExtractedProductSchema
from app.schemas.matching import ProductMatchListSchema
from app.schemas.validation import ValidationReportSchema
from app.schemas.inventory import InventoryUpdateRequestSchema
from app.schemas.summary import SummaryReportSchema, CalendarEventSchema, NotificationSchema


class RetailPilotState(TypedDict, total=False):
    """
    LangGraph State dictionary representing the entire lifecycle of an invoice processing run.
    Passed between LangGraph nodes with typed dictionary keys.
    """

    # 1. Invoice Identification & Drive Info
    invoice_file_path: Optional[str]
    invoice_file_id: Optional[str]
    invoice_file_name: Optional[str]

    # 2. Extracted Data & Match Payload (from CrewAI Agents)
    invoice_metadata: Optional[Dict[str, Any]]
    extracted_products: Optional[List[Dict[str, Any]]]
    matched_products: Optional[Dict[str, Any]]

    # 3. Validation & Update Payload
    validation_report: Optional[Dict[str, Any]]
    inventory_updates: Optional[Dict[str, Any]]
    summary_report: Optional[Dict[str, Any]]

    # 4. Human-in-the-Loop Approval State
    approval_status: str  # "PENDING", "APPROVED", "REJECTED"
    human_comments: Optional[str]
    manager_override_quantities: Optional[Dict[str, float]]
    use_mock_ocr: Optional[bool]

    # 5. Post-Approval MCP Execution Outputs
    postgres_update_result: Optional[Dict[str, Any]]
    calendar_event: Optional[Dict[str, Any]]
    notification: Optional[Dict[str, Any]]

    # 6. Workflow Control & Fault Tolerance
    workflow_status: str  # "DETECTED", "CREW_PROCESSING", "WAITING_FOR_APPROVAL", "COMMITTING", "COMPLETED", "FAILED"
    retry_count: int
    max_retries: int
    error_logs: List[str]
    last_error: Optional[str]


class RetailPilotStatePydantic(BaseModel):
    """
    Pydantic representation of the LangGraph state for strict serialization and API exchange.
    """

    invoice_file_path: Optional[str] = None
    invoice_file_name: Optional[str] = None

    invoice_metadata: Optional[InvoiceMetadataSchema] = None
    extracted_products: List[ExtractedProductSchema] = Field(default_factory=list)
    matched_products: Optional[ProductMatchListSchema] = None

    validation_report: Optional[ValidationReportSchema] = None
    inventory_updates: Optional[InventoryUpdateRequestSchema] = None
    summary_report: Optional[SummaryReportSchema] = None

    approval_status: str = Field(default="PENDING", description="PENDING | APPROVED | REJECTED")
    human_comments: Optional[str] = None

    postgres_update_result: Optional[Dict[str, Any]] = None
    calendar_event: Optional[CalendarEventSchema] = None
    notification: Optional[NotificationSchema] = None

    use_mock_ocr: bool = Field(default=False, description="Whether to use local mock OCR instead of Gemini Vision")
    workflow_status: str = Field(default="DETECTED")
    retry_count: int = 0
    max_retries: int = 3
    error_logs: List[str] = Field(default_factory=list)
    last_error: Optional[str] = None
