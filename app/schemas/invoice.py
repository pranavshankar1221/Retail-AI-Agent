from datetime import date
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict


class InvoiceMetadataSchema(BaseModel):
    """Extracted top-level metadata from invoice."""
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    supplier_name: str = Field(..., description="Name of the supplier or vendor")
    invoice_number: str = Field(..., description="Unique invoice identification number")
    invoice_date: str = Field(..., description="Date of the invoice (YYYY-MM-DD or formatted string)")
    gst_number: Optional[str] = Field(default=None, description="GST / Tax Identification Number of supplier")
    invoice_total: float = Field(..., description="Total payable amount of the invoice")


class ExtractedProductSchema(BaseModel):
    """Line item product extracted from invoice OCR."""
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    line_number: Optional[int] = Field(default=None, description="Line index on the invoice")
    product_name: str = Field(..., description="Name or description of the product")
    quantity: float = Field(..., description="Purchased quantity")
    unit: str = Field(default="PCS", description="Unit of measurement (e.g. PCS, KG, BOX, LTR)")
    price: float = Field(..., description="Unit purchase price before tax")
    tax: float = Field(default=0.0, description="Tax amount or tax percentage")
    mrp: float = Field(..., description="Maximum Retail Price (MRP)")
    total_amount: Optional[float] = Field(default=None, description="Calculated line total amount")

    def model_post_init(self, __context) -> None:
        if self.total_amount is None:
            self.total_amount = round(self.quantity * self.price + self.tax, 2)


class OCRResultSchema(BaseModel):
    """Structured OCR extraction result containing metadata and line items."""
    model_config = ConfigDict(extra="ignore")

    metadata: InvoiceMetadataSchema
    products: List[ExtractedProductSchema] = Field(default_factory=list)
    raw_text: Optional[str] = Field(default=None, description="Raw extracted OCR text for audit")
