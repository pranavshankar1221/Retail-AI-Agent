import asyncio
import base64
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image
import pypdf
from io import BytesIO

from app.config import settings
from app.schemas.invoice import OCRResultSchema, InvoiceMetadataSchema, ExtractedProductSchema
from app.utils.logger import logger
from extractor import extract_invoice_data


# ---------------------------------------------------------------------------
# PaddleOCR output normalizer
# ---------------------------------------------------------------------------
# PaddleOCR output structure varies across versions:
#   v2.x:  [ [[bbox], (text, conf)], ... ]           (flat list of lines)
#   v3.x:  [ [ [[bbox], (text, conf)], ... ] ]        (list of pages, each page is a list of lines)
#   Some builds may return None for empty pages.
#
# parse_paddleocr_output() handles ALL of these and returns a consistent
# normalized list regardless of version.
# ---------------------------------------------------------------------------

def _is_ocr_line(item: Any) -> bool:
    """Check if an item looks like a single PaddleOCR detection line: [[bbox], (text, conf)]."""
    if not isinstance(item, (list, tuple)) or len(item) < 2:
        return False
    bbox_candidate = item[0]
    text_candidate = item[1]
    # bbox should be a list of coordinate pairs (list of lists) or a flat list of numbers
    if not isinstance(bbox_candidate, (list, tuple)):
        return False
    # text_candidate should be a tuple/list (text, conf) or a plain string
    if isinstance(text_candidate, (tuple, list)):
        return len(text_candidate) >= 1 and isinstance(text_candidate[0], str)
    if isinstance(text_candidate, str):
        return True
    return False


def _extract_line_data(item: Any) -> Optional[Dict[str, Any]]:
    """Extract text, confidence, and bounding box from a single OCR detection line.

    Handles both tuple-style (text, conf) and plain-string text candidates.
    Returns None if the item cannot be parsed.
    """
    if not isinstance(item, (list, tuple)) or len(item) < 2:
        return None

    bbox_raw = item[0]
    text_candidate = item[1]

    # --- Parse text and confidence ---
    if isinstance(text_candidate, (tuple, list)):
        text = str(text_candidate[0]).strip() if len(text_candidate) >= 1 else ""
        confidence = float(text_candidate[1]) if len(text_candidate) >= 2 else 0.0
    elif isinstance(text_candidate, str):
        text = text_candidate.strip()
        confidence = 0.0
    else:
        return None

    if not text:
        return None

    # --- Parse bounding box ---
    # PaddleOCR returns bbox as [[x1,y1],[x2,y2],[x3,y3],[x4,y4]]
    # Normalize to that format regardless of input shape.
    box: List[List[float]] = []
    try:
        if isinstance(bbox_raw, (list, tuple)) and len(bbox_raw) >= 4:
            if isinstance(bbox_raw[0], (list, tuple)):
                # Already in [[x,y], ...] format
                box = [[float(coord) for coord in point] for point in bbox_raw]
            else:
                # Flat format [x1,y1,x2,y2,x3,y3,x4,y4]
                flat = [float(v) for v in bbox_raw]
                box = [
                    [flat[0], flat[1]],
                    [flat[2], flat[3]],
                    [flat[4], flat[5]] if len(flat) > 5 else [flat[2], flat[3]],
                    [flat[6], flat[7]] if len(flat) > 7 else [flat[0], flat[1]],
                ]
    except (ValueError, TypeError, IndexError):
        box = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]

    return {
        "text": text,
        "confidence": round(confidence, 6),
        "box": box,
    }


def parse_paddleocr_output(result: Any) -> List[Dict[str, Any]]:
    """Normalize raw PaddleOCR output into a flat list of detection records.

    Supports PaddleOCR 2.x (flat), 3.x (page-wrapped), dict-based, and
    mixed nesting. Skips None entries and invalid items gracefully.

    Args:
        result: The raw return value from ``PaddleOCR.ocr()``.

    Returns:
        A list of dicts, each containing:
            - ``text``  (str):  The recognized text.
            - ``confidence`` (float): OCR confidence score (0.0 – 1.0).
            - ``box``   (list): Bounding box as [[x1,y1],[x2,y2],[x3,y3],[x4,y4]].

    Raises:
        ValueError: If *result* is an unsupported type (not list/tuple/None).
    """
    if result is None:
        logger.warning("[OCR Parser] PaddleOCR returned None – no detections.")
        return []

    if not isinstance(result, (list, tuple)):
        raise ValueError(
            f"[OCR Parser] Unexpected PaddleOCR output type: {type(result).__name__}. "
            f"Expected list or tuple."
        )

    parsed: List[Dict[str, Any]] = []

    for item in result:
        if item is None:
            # Empty page – PaddleOCR sometimes returns [None] for blank pages.
            continue

        if _is_ocr_line(item):
            # Direct line: [[bbox], (text, conf)]
            record = _extract_line_data(item)
            if record is not None:
                parsed.append(record)

        elif isinstance(item, (list, tuple)):
            # Nested list – could be a page wrapper or deeper nesting.
            # Recurse to handle arbitrary depth.
            parsed.extend(parse_paddleocr_output(item))

        elif isinstance(item, dict):
            # Dict-based format (some PaddleOCR wrappers return dicts).
            text = str(item.get("text", item.get("words", ""))).strip()
            confidence = float(item.get("score", item.get("confidence", 0.0)))
            box_raw = item.get("box", item.get("bbox", item.get("text_region", [])))
            if text:
                box = []
                try:
                    if isinstance(box_raw, (list, tuple)) and box_raw:
                        if isinstance(box_raw[0], (list, tuple)):
                            box = [[float(c) for c in p] for p in box_raw]
                        else:
                            flat = [float(v) for v in box_raw]
                            box = [
                                [flat[0], flat[1]],
                                [flat[2], flat[3]],
                                [flat[4], flat[5]] if len(flat) > 5 else [flat[2], flat[3]],
                                [flat[6], flat[7]] if len(flat) > 7 else [flat[0], flat[1]],
                            ]
                except (ValueError, TypeError, IndexError):
                    box = [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]
                parsed.append({"text": text, "confidence": round(confidence, 6), "box": box})
        else:
            logger.debug(f"[OCR Parser] Skipping unrecognized item type: {type(item).__name__}")

    # --- Logging ---
    if parsed:
        logger.info(f"[OCR Parser] Total text lines extracted: {len(parsed)}")
        first = parsed[0]
        logger.debug(
            f"[OCR Parser] First record: text='{first['text']}', "
            f"confidence={first['confidence']}, box={first['box']}"
        )
    else:
        logger.warning("[OCR Parser] No text lines could be extracted from PaddleOCR output.")

    return parsed


class OCRTools:
    """OCR utility that uses PaddleOCR for image files and PyPDF for PDFs.

    Returns structured OCRResultSchema regardless of source.
    Compatible with PaddleOCR 2.x and 3.x output formats.
    """

    def __init__(self):
        # PaddleOCR 3.x initialization — matches the parameters confirmed working in test_ocr.py
        self._ocr_engine = None

    @property
    def ocr_engine(self):
        if self._ocr_engine is None:
            from paddleocr import PaddleOCR
            self._ocr_engine = PaddleOCR(
                use_doc_orientation_classify=False,
                use_doc_unwarping=False,
                use_textline_orientation=False,
            )
        return self._ocr_engine

    async def _mock_ocr_result(self, file_path: Path) -> OCRResultSchema:
        """Return a mock result – kept for compatibility when USE_LOCAL_OCR_MOCK=True."""
        return OCRResultSchema(
            metadata=InvoiceMetadataSchema(
                supplier_name="Local Mock Supplier",
                invoice_number=f"MOCK-{file_path.stem.upper()}",
                invoice_date="2026-07-25",
                gst_number="27AAACU1234K1ZV",
                invoice_total=4250.00,
            ),
            products=[],
            raw_text="Local Mock OCR Result",
        )

    async def process_invoice_file(self, file_path: Path, use_mock: bool = False) -> OCRResultSchema:
        """Process an invoice PDF or image and return structured OCR data.

        Args:
            file_path: Path to the PDF or image file.
            use_mock: Force mock OCR regardless of settings.
        """
        logger.info(f"[OCRTools] Processing file for OCR: {file_path}")
        if not file_path.exists():
            raise FileNotFoundError(f"Invoice file not found: {file_path}")

        # Mock handling – respects global setting and explicit flag.
        if use_mock or settings.USE_LOCAL_OCR_MOCK:
            logger.info("[OCRTools] Using local mock OCR for testing")
            return await self._mock_ocr_result(file_path)

        extracted_text = ""
        raw_ocr_result = None

        # --- PDF handling ---------------------------------------------------
        if file_path.suffix.lower() == ".pdf":
            try:
                reader = pypdf.PdfReader(str(file_path))
                for page in reader.pages:
                    text = page.extract_text()
                    if text:
                        extracted_text += text + "\n"
            except Exception as e:
                logger.warning(f"[OCRTools] PDF text extraction warning: {e}")

        # --- Image handling (PNG/JPG/JPEG) ---------------------------------
        if file_path.suffix.lower() in [".png", ".jpg", ".jpeg"]:
            try:
                result = self.ocr_engine.ocr(str(file_path))

                # Log the detected output structure for debugging
                if isinstance(result, (list, tuple)):
                    logger.info(
                        f"[OCRTools] PaddleOCR returned {type(result).__name__} "
                        f"with {len(result)} top-level element(s)"
                    )
                else:
                    logger.info(f"[OCRTools] PaddleOCR returned type: {type(result).__name__}")

                # Normalize the output via the version-agnostic parser
                parsed_lines = parse_paddleocr_output(result)
                raw_ocr_result = result  # Keep raw result for the extractor

                # Build extracted text from normalized records
                for record in parsed_lines:
                    extracted_text += record["text"] + "\n"

                logger.info(f"[OCRTools] Extracted {len(parsed_lines)} text lines from image")

            except ValueError as ve:
                logger.error(f"[OCRTools] PaddleOCR output parsing error: {ve}")
                raise RuntimeError(f"PaddleOCR output parsing failed for {file_path}: {ve}") from ve
            except Exception as e:
                logger.error(f"[OCRTools] PaddleOCR failed: {e}")
                raise RuntimeError(f"PaddleOCR failed for {file_path}: {e}") from e

        # If no text extracted, raise an informative error.
        if not extracted_text.strip():
            logger.warning("[OCRTools] No text could be extracted from the provided file.")
            raise RuntimeError("OCR extraction produced empty result")

        # -------------------------------------------------------------------
        # Use the extractor module to parse raw OCR into structured invoice
        # data. If the raw PaddleOCR result is available (image path), pass
        # it directly for bounding-box-aware extraction. Otherwise fall back
        # to basic text parsing.
        # -------------------------------------------------------------------
        try:
            if raw_ocr_result is not None:
                # Use the full extractor pipeline (regex + keyword + bbox analysis)
                structured = extract_invoice_data(raw_ocr_result)
                store = structured.get("store", {})
                invoice = structured.get("invoice", {})
                items = structured.get("items", [])

                metadata = InvoiceMetadataSchema(
                    supplier_name=store.get("name", ""),
                    invoice_number=invoice.get("invoice_number", ""),
                    invoice_date=invoice.get("invoice_date", ""),
                    gst_number=store.get("gstin"),
                    invoice_total=float(invoice.get("grand_total", 0.0)),
                )

                products = []
                for idx, item in enumerate(items, start=1):
                    products.append(ExtractedProductSchema(
                        line_number=idx,
                        product_name=item.get("product_name", ""),
                        quantity=float(item.get("quantity", 0)),
                        unit=item.get("unit", "PCS"),
                        price=float(item.get("unit_price", 0)),
                        tax=float(item.get("gst_percent", 0)),
                        mrp=float(item.get("total_price", 0)),
                        total_amount=float(item.get("total_price", 0)),
                    ))

                logger.info(
                    f"[OCRTools] Structured extraction complete. "
                    f"Supplier: '{metadata.supplier_name}', "
                    f"Invoice: '{metadata.invoice_number}', "
                    f"Products: {len(products)}"
                )
                return OCRResultSchema(
                    metadata=metadata,
                    products=products,
                    raw_text=extracted_text,
                )
            else:
                # PDF path – attempt JSON parsing as fallback
                data = json.loads(extracted_text)
                metadata = InvoiceMetadataSchema(**data.get("metadata", {}))
                products = [ExtractedProductSchema(**p) for p in data.get("products", [])]
                logger.info(
                    f"[OCRTools] Parsed OCR JSON successfully. "
                    f"Supplier: '{metadata.supplier_name}', Products: {len(products)}"
                )
                return OCRResultSchema(metadata=metadata, products=products, raw_text=extracted_text)

        except Exception as parse_err:
            logger.error(f"[OCRTools] Failed to parse OCR output: {parse_err}")
            # Return raw text so the caller can still proceed.
            return OCRResultSchema(
                metadata=InvoiceMetadataSchema(
                    supplier_name="",
                    invoice_number="",
                    invoice_date="",
                    gst_number=None,
                    invoice_total=0.0,
                ),
                products=[],
                raw_text=extracted_text,
            )
