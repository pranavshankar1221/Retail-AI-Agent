from typing import Any, Dict, Optional
from pydantic import BaseModel, Field


class ApprovalDecisionPayload(BaseModel):
    """Payload sent by store manager for Human-in-the-Loop decision."""
    approved: bool = Field(..., description="True to approve inventory update, False to reject")
    comments: Optional[str] = Field(default=None, description="Optional manager feedback or rejection reason")
    adjusted_quantities: Optional[Dict[str, float]] = Field(
        default=None,
        description="Optional manual overrides for product quantities by SKU/Name"
    )


class ProcessInvoiceRequestPayload(BaseModel):
    """Payload to trigger manual or webhook-based invoice processing."""
    file_path: Optional[str] = Field(default=None, description="Local or remote path to invoice PDF/Image")
    folder_id: Optional[str] = Field(default=None, description="Target Google Drive folder ID override")


class APIResponse(BaseModel):
    """Standardized API response contract."""
    success: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
