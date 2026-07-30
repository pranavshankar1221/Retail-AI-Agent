from enum import Enum
from datetime import datetime
from typing import List
from pydantic import BaseModel, Field, ConfigDict


class IssueType(str, Enum):
    DUPLICATE_PRODUCT = "DUPLICATE_PRODUCT"
    UNKNOWN_PRODUCT = "UNKNOWN_PRODUCT"
    QUANTITY_MISMATCH = "QUANTITY_MISMATCH"
    PRICE_MISMATCH = "PRICE_MISMATCH"
    INVALID_SKU = "INVALID_SKU"
    MISSING_FIELD = "MISSING_FIELD"
    LOW_CONFIDENCE = "LOW_CONFIDENCE"


class SeverityLevel(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"


class ValidationIssueSchema(BaseModel):
    """Specific discrepancy or anomaly found during validation."""
    model_config = ConfigDict(extra="ignore")

    issue_type: IssueType
    severity: SeverityLevel = SeverityLevel.WARNING
    product_name: str
    description: str
    expected_value: str = ""
    found_value: str = ""


class ValidationReportSchema(BaseModel):
    """Validation report summarizing errors, duplicates, and unknown products."""
    model_config = ConfigDict(extra="ignore")

    is_valid: bool = Field(default=True, description="True if no critical errors found")
    total_products_checked: int = 0
    duplicate_count: int = 0
    unknown_product_count: int = 0
    discrepancy_count: int = 0
    issues: List[ValidationIssueSchema] = Field(default_factory=list)
    validation_timestamp: datetime = Field(default_factory=datetime.utcnow)
