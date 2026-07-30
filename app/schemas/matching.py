from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, ConfigDict
from app.schemas.invoice import ExtractedProductSchema


class MatchType(str, Enum):
    EXACT = "EXACT"
    FUZZY = "FUZZY"
    SEMANTIC = "SEMANTIC"
    UNMATCHED = "UNMATCHED"


class MatchedProductSchema(BaseModel):
    """Result of matching an extracted product against the inventory database."""
    model_config = ConfigDict(extra="ignore")

    extracted_product: ExtractedProductSchema
    matched_product_id: Optional[int] = Field(default=None, description="Database ID of matched product")
    matched_sku: Optional[str] = Field(default=None, description="Existing SKU code in database")
    matched_name: Optional[str] = Field(default=None, description="Matched product name in database")
    match_type: MatchType = Field(default=MatchType.UNMATCHED, description="Method of matching")
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0, description="Match confidence score between 0.0 and 1.0")


class ProductMatchListSchema(BaseModel):
    """Collection of product match results."""
    model_config = ConfigDict(extra="ignore")

    matches: List[MatchedProductSchema] = Field(default_factory=list)
    average_confidence: float = Field(default=0.0)
