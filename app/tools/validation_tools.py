from typing import List
from datetime import datetime
from app.config import settings
from app.schemas.matching import MatchedProductSchema, MatchType
from app.schemas.validation import (
    ValidationReportSchema,
    ValidationIssueSchema,
    IssueType,
    SeverityLevel,
)
from app.utils.logger import logger


class ValidationTools:
    """
    Validation engine to detect duplicates, unknown products, price/quantity discrepancies,
    missing fields, and low confidence matches across invoice line items.
    """

    def validate_matched_products(
        self,
        matched_products: List[MatchedProductSchema]
    ) -> ValidationReportSchema:
        """
        Executes audit checks on matched products and produces a comprehensive ValidationReportSchema.
        """
        issues: List[ValidationIssueSchema] = []
        seen_names = set()
        duplicate_count = 0
        unknown_count = 0
        discrepancy_count = 0
        is_valid = True

        for item in matched_products:
            prod = item.extracted_product
            p_name = prod.product_name.strip()

            # 1. Duplicate check within same invoice
            if p_name.lower() in seen_names:
                duplicate_count += 1
                issues.append(ValidationIssueSchema(
                    issue_type=IssueType.DUPLICATE_PRODUCT,
                    severity=SeverityLevel.WARNING,
                    product_name=p_name,
                    description=f"Duplicate entry for product '{p_name}' detected in invoice.",
                    found_value=p_name
                ))
            else:
                seen_names.add(p_name.lower())

            # 2. Unknown Product / Unmatched check
            if item.match_type == MatchType.UNMATCHED or item.matched_product_id is None:
                unknown_count += 1
                issues.append(ValidationIssueSchema(
                    issue_type=IssueType.UNKNOWN_PRODUCT,
                    severity=SeverityLevel.INFO,
                    product_name=p_name,
                    description=f"Product '{p_name}' not found in inventory catalog. New product entry will be created upon approval.",
                    found_value=p_name
                ))

            # 3. Low Confidence Match check
            elif item.confidence_score < settings.SIMILARITY_THRESHOLD:
                discrepancy_count += 1
                issues.append(ValidationIssueSchema(
                    issue_type=IssueType.LOW_CONFIDENCE,
                    severity=SeverityLevel.WARNING,
                    product_name=p_name,
                    description=f"Low confidence match ({item.confidence_score*100:.1f}%) for '{p_name}' matched to '{item.matched_name}'.",
                    expected_value=p_name,
                    found_value=str(item.matched_name)
                ))

            # 4. Missing Fields check
            if prod.quantity <= 0:
                is_valid = False
                issues.append(ValidationIssueSchema(
                    issue_type=IssueType.QUANTITY_MISMATCH,
                    severity=SeverityLevel.ERROR,
                    product_name=p_name,
                    description=f"Invalid or missing quantity ({prod.quantity}) for product '{p_name}'.",
                    found_value=str(prod.quantity)
                ))

            if prod.price < 0:
                is_valid = False
                issues.append(ValidationIssueSchema(
                    issue_type=IssueType.PRICE_MISMATCH,
                    severity=SeverityLevel.ERROR,
                    product_name=p_name,
                    description=f"Invalid price ({prod.price}) for product '{p_name}'.",
                    found_value=str(prod.price)
                ))

        report = ValidationReportSchema(
            is_valid=is_valid and (len([i for i in issues if i.severity == SeverityLevel.ERROR]) == 0),
            total_products_checked=len(matched_products),
            duplicate_count=duplicate_count,
            unknown_product_count=unknown_count,
            discrepancy_count=discrepancy_count,
            issues=issues,
            validation_timestamp=datetime.utcnow()
        )

        logger.info(
            f"[ValidationTools] Audit finished. Checked: {report.total_products_checked}, "
            f"Duplicates: {duplicate_count}, Unknown: {unknown_count}, Valid: {report.is_valid}"
        )
        return report
