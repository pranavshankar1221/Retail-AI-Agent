"""
extractor.py — Invoice extraction from PaddleOCR output.

Extraction rules (matching the LLM extraction prompt):
  1. Product name: only the human-readable product title.
  2. Strip leading serial / line numbers.
  3. Skip HSN / SAC codes (4–8 standalone digits).
  4. Skip GST percentage tokens from product names.
  5. Strip noise labels (Original For Recipient, Tax Invoice, etc.).
  6. Invoice number: only from labelled fields (Invoice No, Bill No, GRN…).
  7. Invoice total: only from Grand Total / Net Amount / Amount Payable.
  8. Quantity: first small number (≤ 999) on the row — never an HSN code.
  9. Column semantics: rightmost number = line total; derive unit_price from total ÷ qty.

Only this file is modified.  OCR engine, LangGraph, CrewAI, PostgreSQL MCP,
Calendar MCP, Notification system, and output schema are all untouched.
"""

import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------------------
# Compiled regex constants
# ---------------------------------------------------------------------------

GSTIN_REGEX = re.compile(
    r"\b[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z]{1}[1-9A-Z]{1}Z[0-9A-Z]{1}\b",
    re.IGNORECASE,
)
PHONE_REGEX = re.compile(r"(?:\+91[\-\s]?|0?)(\d{10})\b")
DATE_REGEXS = [
    re.compile(r"\b(\d{2}[\/\-]\d{2}[\/\-]\d{4})\b"),
    re.compile(r"\b(\d{4}[\/\-]\d{2}[\/\-]\d{2})\b"),
    re.compile(r"\b(\d{2}\s+[A-Za-z]{3,9}\s+\d{4})\b"),
    re.compile(r"\b(\d{1,2}[\/\-]\d{1,2}[\/\-]\d{2,4})\b"),
    re.compile(r"\b(\d{1,2}[\/\-][A-Za-z]{3,9}[\/\-]\d{2,4})\b", re.IGNORECASE),
    re.compile(r"\b(\d{1,2}\s+[A-Za-z]{3,9}\s+\d{2,4})\b", re.IGNORECASE),
]
TIME_REGEX = re.compile(r"\b(\d{1,2}:\d{2}(?::\d{2})?)\b")
NUMBER_REGEX = re.compile(r"[-+]?[0-9]*\.?[0-9]+(?:,[0-9]{3})*")

# Invoice number: strict label-first matching only.
# Group 1 = the invoice number token.
INVOICE_NUMBER_REGEX = re.compile(
    r"\b(?:invoice\s*(?:no|number|numter|#|id)?|inv\s*(?:no|number|numter|#|id)?|"
    r"bill\s*(?:no|number|numter|#)?|document\s*(?:no|number)|grn|receipt\s*no|voucher\s*(?:no|number)|"
    r"nvotce\s*(?:numter|number|no)?)"
    r"\s*[:\-\.\#]?\s*([A-Z0-9][A-Z0-9\-/]{1,30})",
    re.IGNORECASE,
)

# Tokens that must NEVER be returned as an invoice number.
_INVOICE_NUMBER_BLACKLIST = re.compile(
    r"^(ORIGINAL|DUPLICATE|TRIPLICATE|RECIPIENT|COPY|CUSTOMER|"
    r"OFFICE|FOR|TAX|INVOICE|BILL|GST|SUPPLIER|VENDOR)$",
    re.IGNORECASE,
)

# Standalone 4-8 digit tokens → HSN / SAC / item code
HSN_CODE_REGEX = re.compile(r"^\d{4,8}$")

# OCR artifacts to strip from product names
OCR_ARTIFACT_RE = re.compile(r"[>\|_~@#\^]")

# Trailing packaging specs, e.g. "1KGS", "500ML", "250G" at end of name
TRAILING_PACKAGING_RE = re.compile(
    r"\s+\d+\s*(?:KGS?|LTR?S?|ML|GM?S?|NOS?|PCS?)\s*$",
    re.IGNORECASE,
)

# Noise labels that must never appear in product names (Rule 5)
NOISE_LABEL_PATTERNS: List[str] = [
    "original for recipient",
    "duplicate copy",
    "tax invoice",
    "original copy",
    "triplicate copy",
    "customer copy",
    "office copy",
]

TOTAL_KEYWORDS = [
    "grand total", "net amount", "total amount", "amount payable",
    "invoice total", "total payable", "net payable", "bill amount",
]
SUBTOTAL_KEYWORDS = ["subtotal", "sub total", "amount before tax", "taxable amount", "taxable value"]
DISCOUNT_KEYWORDS = ["discount", "less discount", "disc"]
CGST_KEYWORDS = ["cgst"]
SGST_KEYWORDS = ["sgst"]
IGST_KEYWORDS = ["igst"]
PAYMENT_KEYWORDS = ["payment mode", "paid via", "payment type", "paid by", "payment"]
CUSTOMER_KEYWORDS = ["customer", "bill to", "ship to", "consignee", "buyer"]

UNIT_KEYWORDS = {
    "pcs", "pcs.", "pos", "pos.", "kg", "kgs", "g", "gm", "gms", "ltr", "ltrs", "litre", "liters",
    "ml", "box", "nos", "pack", "pkts", "meter", "mtr", "m", "roll", "unit",
    "bag", "bags", "begs", "doz", "dozen", "pair", "pairs", "set", "sets", "can",
}

# Quantity must be a small positive number ≤ 9999 with up to 3 decimal places.
_QUANTITY_RE = re.compile(r"^\d{1,4}(?:\.\d{1,3})?$")

# Regex that identifies a valid quantity token
_SMALL_INT_RE = re.compile(r"^\d{1,3}$")


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class OCRSegment:
    text: str
    confidence: float
    bbox: Tuple[float, float, float, float]
    left: float
    top: float
    right: float
    bottom: float
    mid_x: float
    mid_y: float


@dataclass
class OCRRow:
    segments: List[OCRSegment]
    text: str
    top: float
    left: float
    bottom: float
    right: float
    mid_y: float


# ---------------------------------------------------------------------------
# Low-level text helpers
# ---------------------------------------------------------------------------

def _clean_text(value: str) -> str:
    text = re.sub(r"[\u2013\u2014\u2015\u2212]", "-", value)
    text = re.sub(r"\s+", " ", text.strip())
    return text


def _parse_number(value: str) -> Optional[float]:
    if not value:
        return None
    cleaned = value.replace(",", "").replace("₹", "").replace("Rs", "").replace("INR", "")
    cleaned = cleaned.strip()
    if cleaned.endswith("%"):
        cleaned = cleaned[:-1].strip()
    try:
        return float(cleaned)
    except ValueError:
        return None


def _parse_percent(value: str) -> Optional[float]:
    if not value:
        return None
    if value.endswith("%"):
        return _parse_number(value)
    if 0 < len(value) <= 3 and value.replace(".", "").isdigit():
        val = _parse_number(value)
        if val is not None and 0 <= val <= 100:
            return val
    return None


def _find_regex_value(text: str, regex: re.Pattern) -> Optional[str]:
    match = regex.search(text)
    if match:
        return match.group(1)
    return None


def _extract_value_after_key(text: str, key_patterns: Sequence[str]) -> Optional[str]:
    lowered = text.lower()
    for key in key_patterns:
        index = lowered.find(key)
        if index == -1:
            continue
        remainder = text[index + len(key):]
        parts = re.split(r"[:\-\n]+", remainder, maxsplit=1)
        if len(parts) > 1 and parts[1].strip():
            return _clean_text(parts[1])
        elif parts and parts[0].strip():
            return _clean_text(parts[0])
    return None


def _extract_phone_numbers(text: str) -> List[str]:
    phones = []
    for match in PHONE_REGEX.finditer(text):
        phones.append(match.group(1))
    return phones


def _extract_gstin(text: str) -> Optional[str]:
    match = GSTIN_REGEX.search(text)
    if match:
        return match.group(0).upper()
    return None


def _extract_date(text: str) -> Optional[str]:
    for regex in DATE_REGEXS:
        match = regex.search(text)
        if match:
            cand = match.group(1)
            parts = re.split(r"[\/\-\s]+", cand)
            if len(parts) >= 2:
                if parts[0] in ["00", "0001"] or parts[1] == "00":
                    continue
            return cand
    return None


def _extract_time(text: str) -> Optional[str]:
    match = TIME_REGEX.search(text)
    if match:
        return match.group(1)
    return None


# ---------------------------------------------------------------------------
# Product name cleaning
# ---------------------------------------------------------------------------

def _clean_product_name(name: str) -> str:
    """Remove OCR artifacts, noise labels, stray punctuation, and leading serial numbers from a product name."""
    # 0. Strip leading serial numbers (e.g. "1 ", "2 ", "01 ", "1. ", "2. ")
    name = re.sub(r"^\s*\d{1,3}[\.\)\-]?\s+", "", name)

    # 1. Remove noise labels
    lowered = name.lower()
    for label in NOISE_LABEL_PATTERNS:
        if label in lowered:
            name = re.sub(re.escape(label), "", name, flags=re.IGNORECASE)

    # 2. Remove stray OCR symbols (>, |, _, ~, @, #, ^)
    name = OCR_ARTIFACT_RE.sub(" ", name)

    # 3. Remove lone trailing or leading punctuation (e.g. "-" at end, stray ":", trailing dots)
    name = re.sub(r"\s+[-:/,;.]+\s*$", "", name)
    name = re.sub(r"^\s*[-:/,;.]+\s+", "", name)

    # 4. Normalise whitespace
    return re.sub(r"\s+", " ", name).strip()


# ---------------------------------------------------------------------------
# HSN / quantity token classification
# ---------------------------------------------------------------------------

def _is_hsn_code(token: str) -> bool:
    """True if token is a standalone 4-8 digit integer (HSN/SAC code)."""
    return bool(HSN_CODE_REGEX.match(token.replace(",", "")))


def _is_valid_quantity(token: str) -> bool:
    """True if token looks like a plausible quantity (≤ 9999, not an HSN code)."""
    cleaned = token.replace(",", "")
    if not _QUANTITY_RE.match(cleaned):
        return False
    value = _parse_number(cleaned)
    return value is not None and 0 < value <= 9999


# ---------------------------------------------------------------------------
# OCR flattening / segmenting
# ---------------------------------------------------------------------------

def _is_paddle_ocr_line(item: Any) -> bool:
    """Return True only if item is a single OCR detection line [bbox, candidate].

    PaddleOCR 3.x wraps results in page lists [[line1, line2, ...]].
    Without this guard the page list is mistaken for a single line, causing
    float() to crash on item[1] which would be another list.
    """
    if not isinstance(item, (list, tuple)) or len(item) < 2:
        return False
    bbox_candidate = item[0]
    text_candidate = item[1]
    if not isinstance(bbox_candidate, (list, tuple)):
        return False
    if isinstance(text_candidate, str):
        return True
    if isinstance(text_candidate, (list, tuple)):
        return len(text_candidate) >= 1 and isinstance(text_candidate[0], str)
    return False


def _extract_segment_from_line(item: Any) -> Optional[OCRSegment]:
    if isinstance(item, dict):
        bbox = item.get("bbox") or item.get("box")
        if not bbox:
            return None
        text = str(item.get("text", "")).strip()
        confidence = float(item.get("score", 0.0))
    elif _is_paddle_ocr_line(item):
        bbox = item[0]
        candidate = item[1]
        if isinstance(candidate, (list, tuple)):
            text = str(candidate[0]).strip()
            confidence = float(candidate[1]) if len(candidate) > 1 else 0.0
        else:
            text = str(candidate).strip()
            confidence = 0.0
    else:
        return None

    if not text:
        return None

    try:
        if isinstance(bbox, (list, tuple)) and len(bbox) >= 2 and isinstance(bbox[0], (list, tuple)):
            # PaddleOCR 3.x: 4 corner points
            xs = [float(pt[0]) for pt in bbox]
            ys = [float(pt[1]) for pt in bbox]
            left, right = min(xs), max(xs)
            top, bottom = min(ys), max(ys)
        else:
            # PaddleOCR 2.x: flat [x1, y1, x2, y2]
            flat = [float(v) for v in bbox]
            if len(flat) < 4:
                return None
            left, top, right, bottom = flat[0], flat[1], flat[2], flat[3]
    except (ValueError, TypeError, IndexError):
        return None

    return OCRSegment(
        text=_clean_text(text),
        confidence=confidence,
        bbox=(left, top, right, bottom),
        left=left,
        top=top,
        right=right,
        bottom=bottom,
        mid_x=(left + right) / 2.0,
        mid_y=(top + bottom) / 2.0,
    )


def _flatten_ocr_result(ocr_result: Any) -> List[OCRSegment]:
    if isinstance(ocr_result, dict):
        for key in ("lines", "ocr_result", "text_lines", "results"):
            if key in ocr_result:
                return _flatten_ocr_result(ocr_result[key])

    segments: List[OCRSegment] = []
    if isinstance(ocr_result, (list, tuple)):
        for item in ocr_result:
            if _is_paddle_ocr_line(item):
                segment = _extract_segment_from_line(item)
                if segment is not None:
                    segments.append(segment)
            elif isinstance(item, (list, tuple)):
                segments.extend(_flatten_ocr_result(item))
            elif isinstance(item, dict):
                segment = _extract_segment_from_line(item)
                if segment is not None:
                    segments.append(segment)
            elif isinstance(item, str):
                cleaned = _clean_text(item)
                if cleaned:
                    segments.append(
                        OCRSegment(
                            text=cleaned,
                            confidence=0.0,
                            bbox=(0.0, 0.0, 0.0, 0.0),
                            left=0.0, top=0.0, right=0.0, bottom=0.0,
                            mid_x=0.0, mid_y=0.0,
                        )
                    )
    return segments


def _group_segments_into_rows(segments: List[OCRSegment]) -> List[OCRRow]:
    if not segments:
        return []
    # Sort primarily by vertical midpoint, secondarily by left edge
    segments = sorted(segments, key=lambda seg: (seg.mid_y, seg.left))
    rows: List[OCRRow] = []
    current_segments: List[OCRSegment] = [segments[0]]

    for segment in segments[1:]:
        avg_h = sum(s.bottom - s.top for s in current_segments) / len(current_segments)
        seg_h = segment.bottom - segment.top
        min_h = min(avg_h, seg_h)
        
        # Adaptive threshold: max 6.0px or 40% of min segment height (capped at 6.5px)
        threshold = max(3.0, min(6.5, min_h * 0.40))
        
        current_y = sum(s.mid_y for s in current_segments) / len(current_segments)
        delta_y = abs(segment.mid_y - current_y)

        row_top = min(s.top for s in current_segments)
        row_bottom = max(s.bottom for s in current_segments)
        overlap = max(0.0, min(row_bottom, segment.bottom) - max(row_top, segment.top))
        overlap_ratio = overlap / max(1.0, seg_h)

        if delta_y <= threshold or overlap_ratio >= 0.45:
            current_segments.append(segment)
        else:
            rows.append(_build_row(current_segments))
            current_segments = [segment]

    if current_segments:
        rows.append(_build_row(current_segments))
    return rows


def _build_row(segments: List[OCRSegment]) -> OCRRow:
    sorted_segments = sorted(segments, key=lambda seg: seg.left)
    row_text = " ".join(seg.text for seg in sorted_segments).strip()
    left = min(seg.left for seg in sorted_segments)
    top = min(seg.top for seg in sorted_segments)
    right = max(seg.right for seg in sorted_segments)
    bottom = max(seg.bottom for seg in sorted_segments)
    mid_y = sum(seg.mid_y for seg in sorted_segments) / len(sorted_segments)
    return OCRRow(
        segments=sorted_segments,
        text=_clean_text(row_text),
        top=top,
        left=left,
        bottom=bottom,
        right=right,
        mid_y=mid_y,
    )


# ---------------------------------------------------------------------------
# Row helpers
# ---------------------------------------------------------------------------

def _find_best_match_row(rows: List[OCRRow], patterns: Sequence[str]) -> Optional[OCRRow]:
    for row in rows:
        lower = row.text.lower()
        if any(pattern in lower for pattern in patterns):
            return row
    return None


def _tokenize_row_values(text: str) -> List[str]:
    tokens = re.split(r"[\s,:;|]+", text)
    return [token for token in tokens if token]


def _collect_numbers(text: str) -> List[float]:
    """Collect all numeric values from text (commas in numbers handled)."""
    numbers: List[float] = []
    # Match comma-separated numbers and plain floats
    for token in re.split(r"[\s:;|]+", text):
        token = token.strip(",")
        if not token:
            continue
        # Skip pure percentage tokens from this list
        if token.endswith("%"):
            continue
        num = _parse_number(token)
        if num is not None:
            numbers.append(num)
    return numbers


def _is_total_row(text: str) -> bool:
    lowered = text.lower().strip()
    if lowered.startswith("total ") or lowered == "total" or lowered.startswith("total:"):
        return True
    return any(keyword in lowered for keyword in [
        "subtotal", "grand total", "total amount", "net amount",
        "amount payable", "net payable", "bill amount", "total tax", "total in words",
    ])


def _is_header_row(text: str) -> bool:
    lowered = text.lower()
    header_words = ["qty", "quantity", "rate", "taxable", "gst%", "cgst", "sgst", "igst", "hsn"]
    # Broad words only count if multiple appear together
    broad_words = ["item", "price", "amount", "total", "gst"]
    header_count = sum(1 for w in header_words if w in lowered)
    broad_count = sum(1 for w in broad_words if w in lowered)
    return header_count >= 1 or broad_count >= 3


# ---------------------------------------------------------------------------
# Header & Column Spatial Mapping
# ---------------------------------------------------------------------------

@dataclass
class ColumnHeader:
    col_type: str  # "SERIAL", "NAME", "HSN", "QTY", "UNIT", "RATE", "TAX", "AMOUNT"
    left: float
    right: float
    mid_x: float


def _classify_header_label(text: str) -> Optional[str]:
    t = text.lower().strip()
    if any(k in t for k in ["s.no", "sl no", "sl.no", "sr.no", "serial", "item no", "sl."]):
        return "SERIAL"
    if any(k in t for k in ["description", "item", "product", "particulars", "details"]):
        return "NAME"
    if "hsn" in t or "sac" in t:
        return "HSN"
    if any(k in t for k in ["qty", "quantity", "qnty"]):
        return "QTY"
    if any(k in t for k in ["unit", "uom", "pkg"]):
        return "UNIT"
    if any(k in t for k in ["rate", "unit price", "price", "mrp", "cost"]):
        return "RATE"
    if any(k in t for k in ["taxable", "tax", "gst", "cgst", "sgst", "igst", "vat"]):
        return "TAX"
    if any(k in t for k in ["amount", "total", "net amount", "val", "value"]):
        return "AMOUNT"
    return None


def _build_column_header_map(header_row: Optional[OCRRow]) -> List[ColumnHeader]:
    if not header_row or not header_row.segments:
        return []

    segs = sorted(header_row.segments, key=lambda s: s.left)
    recognized: List[Tuple[str, OCRSegment]] = []

    for seg in segs:
        text_lower = seg.text.lower().strip()
        col_type = _classify_header_label(text_lower)
        if col_type:
            recognized.append((col_type, seg))

    if not recognized:
        return []

    # Check if AMOUNT header is missing and need synthetic AMOUNT header at the right end
    has_amount = any(ct == "AMOUNT" for ct, _ in recognized)
    last_col_type, last_seg = recognized[-1]
    if not has_amount and last_col_type in ["TAX", "RATE", "UNIT", "QTY", "HSN"]:
        synth_mid = last_seg.right + 30.0
        synth_seg = OCRSegment(
            text="AMOUNT",
            confidence=1.0,
            bbox=(last_seg.right + 10.0, last_seg.top, last_seg.right + 60.0, last_seg.bottom),
            left=last_seg.right + 10.0,
            top=last_seg.top,
            right=last_seg.right + 60.0,
            bottom=last_seg.bottom,
            mid_x=synth_mid,
            mid_y=last_seg.mid_y,
        )
        recognized.append(("AMOUNT", synth_seg))

    headers: List[ColumnHeader] = []
    for idx, (col_type, seg) in enumerate(recognized):
        mid_x = seg.mid_x
        left_bnd = 0.0 if idx == 0 else (recognized[idx - 1][1].mid_x + mid_x) / 2.0
        right_bnd = 999999.0 if idx == len(recognized) - 1 else (mid_x + recognized[idx + 1][1].mid_x) / 2.0
        headers.append(ColumnHeader(col_type=col_type, left=left_bnd, right=right_bnd, mid_x=mid_x))

    return headers


# ---------------------------------------------------------------------------
# Product row parsing (column-semantic & spatial)
# ---------------------------------------------------------------------------

def _parse_product_row(row: OCRRow, column_headers: Optional[List[ColumnHeader]] = None) -> Optional[Dict[str, Any]]:
    """Parse a single OCR row into a structured product dict using spatial column header mapping with fallback.

    Table Columns: Item | HSN | Qty | Unit | Rate | Tax | Amount
    """
    lower_text = row.text.lower()

    # --- Guard: skip non-product rows ----------------------------------------
    if _is_header_row(row.text):
        return None

    # Summary / total rows
    if any(kw in lower_text for kw in [
        "subtotal", "grand total", "total amount", "discount",
        "invoice total", "net amount", "amount payable", "net payable",
    ]):
        return None

    # Invoice metadata rows (Rule 6 – these are not product lines)
    if any(kw in lower_text for kw in [
        "invoice no", "invoice #", "bill no", "document number",
        "receipt no", "grn", "date:", "time:",
    ]):
        return None

    # Must have at least 2 numbers to be a product row
    all_numbers = _collect_numbers(row.text)
    if len(all_numbers) < 2:
        return None

    spatial_parsed = False
    spatial_name = ""
    spatial_qty: Optional[float] = None
    spatial_unit = ""
    spatial_rate: Optional[float] = None
    spatial_tax: Optional[float] = None
    spatial_amount: Optional[float] = None

    # --- Attempt Spatial Column Mapping if Column Headers Available ----------
    if column_headers:
        col_segments: Dict[str, List[OCRSegment]] = {
            "SERIAL": [], "NAME": [], "HSN": [], "QTY": [],
            "UNIT": [], "RATE": [], "TAX": [], "AMOUNT": []
        }
        for seg in row.segments:
            matched_col = None
            for ch in column_headers:
                if ch.left <= seg.mid_x < ch.right:
                    matched_col = ch.col_type
                    break
            if matched_col:
                col_segments[matched_col].append(seg)

        if col_segments["NAME"]:
            raw_sp_name = " ".join(s.text for s in col_segments["NAME"])
            spatial_name = _clean_product_name(raw_sp_name)

        if col_segments["QTY"]:
            for s in col_segments["QTY"]:
                n = _parse_number(s.text)
                if n is not None and 0 < n <= 9999 and not _is_hsn_code(s.text):
                    spatial_qty = n
                    break

        if col_segments["UNIT"]:
            for s in col_segments["UNIT"]:
                if s.text.lower() in UNIT_KEYWORDS:
                    spatial_unit = s.text.upper()
                    break

        if col_segments["RATE"]:
            for s in col_segments["RATE"]:
                n = _parse_number(s.text)
                if n is not None and n > 0:
                    spatial_rate = n
                    break

        if col_segments["TAX"]:
            for s in col_segments["TAX"]:
                p = _parse_percent(s.text) or _parse_number(s.text)
                if p is not None and 0 <= p <= 100:
                    spatial_tax = p
                    break

        if col_segments["AMOUNT"]:
            for s in col_segments["AMOUNT"]:
                n = _parse_number(s.text)
                if n is not None and n > 0:
                    spatial_amount = n
                    break

        if spatial_name and (spatial_amount is not None or spatial_qty is not None):
            spatial_parsed = True

        if spatial_parsed and spatial_amount is None:
            non_hsn_nums = [n for n in all_numbers if not (n == int(n) and 1000 <= int(n) <= 99999999)]
            if non_hsn_nums:
                spatial_amount = non_hsn_nums[-1]

    # --- Phase 1: tokenise and build product name (Fallback / Supplemental) ---
    tokens = _tokenize_row_values(row.text)
    product_fragments: List[str] = []
    serial_skipped = False
    name_phase_done = False
    found_unit = ""

    for token in tokens:
        if name_phase_done:
            if token.lower() in UNIT_KEYWORDS and not found_unit:
                found_unit = token.upper()
            continue

        num_val = _parse_number(token.replace(",", ""))

        if not serial_skipped and num_val is not None and _small_int(token) and num_val <= 99:
            serial_skipped = True
            continue

        if num_val is not None and _is_hsn_code(token):
            continue

        if token.endswith("%") and _parse_percent(token) is not None:
            continue

        if token.lower() in UNIT_KEYWORDS:
            found_unit = token.upper()
            name_phase_done = True
            continue

        if num_val is not None:
            name_phase_done = True
            continue

        product_fragments.append(token)

    raw_name = " ".join(product_fragments).strip()
    fallback_name = _clean_product_name(raw_name) if raw_name else ""

    product_name = spatial_name if (spatial_parsed and spatial_name) else fallback_name
    product_name = re.sub(r"\s+\d{4,8}\s*$", "", product_name).strip()
    if not product_name or product_name.lower() in ["total", "subtotal", "grand total", "net amount", "total amount", "taxable amount"]:
        return None

    unit_raw = spatial_unit or found_unit or "PCS"
    unit_upper = unit_raw.upper().strip(".")
    if unit_upper in ["POS"]:
        unit = "PCS"
    elif unit_upper in ["BEGS"]:
        unit = "BAGS"
    else:
        unit = unit_upper or "PCS"

    # --- Phase 2: column-semantic numeric assignment -------------------------
    raw_row_tokens = _tokenize_row_values(row.text)
    if raw_row_tokens and _small_int(raw_row_tokens[0]) and len(raw_row_tokens) > 2:
        val0 = _parse_number(raw_row_tokens[0])
        if val0 is not None and 1 <= val0 <= 99:
            raw_row_tokens = raw_row_tokens[1:]

    non_hsn_tokens = [
        t for t in raw_row_tokens
        if not _is_hsn_code(t)
    ]
    non_hsn_numbers: List[float] = []
    for t in non_hsn_tokens:
        if t.endswith("%"):
            continue
        num = _parse_number(t)
        if num is not None:
            non_hsn_numbers.append(num)

    if len(non_hsn_numbers) < 2:
        non_hsn_numbers = all_numbers
        if len(non_hsn_numbers) < 2:
            return None

    gst_percent = spatial_tax if spatial_tax is not None else 0.0
    if gst_percent == 0.0:
        percent_tokens = re.findall(r"(\d{1,3}(?:\.\d+)?)\s*%", row.text)
        if percent_tokens:
            candidate = _parse_number(percent_tokens[-1])
            if candidate is not None and 0 < candidate <= 100:
                gst_percent = candidate

    total_price = spatial_amount if (spatial_parsed and spatial_amount is not None) else non_hsn_numbers[-1]

    quantity = spatial_qty if (spatial_parsed and spatial_qty is not None) else 0.0
    if quantity == 0.0:
        for n in non_hsn_numbers[:-1]:
            if 0 < n <= 999:
                quantity = n
                break

    if quantity == 0.0:
        quantity = 1.0

    # If rightmost number was 0.0 (e.g. zero-tax fields), find the rightmost non-zero candidate amount
    if total_price == 0.0:
        positive_candidates = [n for n in non_hsn_numbers if n > 0 and n != quantity and n <= 999999]
        if positive_candidates:
            total_price = positive_candidates[-1]

    if spatial_rate is not None and spatial_rate > 0:
        unit_price = spatial_rate
    elif quantity > 0:
        unit_price = round(total_price / quantity, 2)
    else:
        unit_price = total_price

    taxable_amount = total_price
    if len(non_hsn_numbers) >= 3 and non_hsn_numbers[-2] > 0:
        taxable_amount = non_hsn_numbers[-2]


    # --- Validation ----------------------------------------------------------
    if quantity > 999:
        quantity = 1.0
        unit_price = total_price

    if unit_price == 1.0 and total_price > 1.0 and quantity > 0:
        unit_price = round(total_price / quantity, 2)

    if quantity > 0 and abs(quantity * unit_price - total_price) > 0.5 * total_price:
        quantity = 1.0
        unit_price = total_price

    return {
        "product_name": product_name,
        "quantity": round(float(quantity), 2),
        "unit": unit,
        "unit_price": round(float(unit_price), 2),
        "gst_percent": round(float(gst_percent), 2),
        "taxable_amount": round(float(taxable_amount), 2),
        "total_price": round(float(total_price), 2),
    }


def _small_int(token: str) -> bool:
    """True if token is a plain integer with ≤ 3 digits."""
    return bool(_SMALL_INT_RE.match(token.replace(",", "")))


# ---------------------------------------------------------------------------
# Item extraction
# ---------------------------------------------------------------------------

def _extract_items(rows: List[OCRRow]) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    header_row = None
    for row in rows:
        if _is_header_row(row.text) and not _is_total_row(row.text):
            header_row = row
            break

    column_headers = _build_column_header_map(header_row) if header_row else []

    start_index = rows.index(header_row) + 1 if header_row else 0
    for row in rows[start_index:]:
        if _is_total_row(row.text) and items:
            break
        item = _parse_product_row(row, column_headers=column_headers)
        if item:
            items.append(item)
    return items


# ---------------------------------------------------------------------------
# Supplier / store name extraction
# ---------------------------------------------------------------------------

def _pick_store_name(rows: List[OCRRow]) -> str:
    """Return the most likely supplier / store name from the first several rows.

    Skips rows that contain invoice metadata keywords, GSTIN, phone numbers,
    or are pure numbers.
    """
    if not rows:
        return ""
    skip_keywords = [
        "invoice", "bill", "gstin", "gst number", "phone", "tel", "contact",
        "mobile", "fax", "email", "date", "time", "no:", "no :", "receipt",
        "original", "duplicate", "tax invoice",
    ]
    for row in rows[:8]:
        lower = row.text.lower()
        if any(kw in lower for kw in skip_keywords):
            continue
        # Skip if it contains a GSTIN
        if GSTIN_REGEX.search(row.text):
            continue
        # Must have at least 3 alphabetic characters
        alpha = re.sub(r"[^A-Za-z ]", "", row.text).strip()
        if len(alpha) >= 3:
            return row.text
    return rows[0].text if rows else ""


def _extract_address(rows: List[OCRRow], store_name: str = "") -> str:
    address_lines: List[str] = []
    skip_kw = ["gstin", "invoice", "invoice no", "date", "tel", "phone", "contact", "gst"]
    for row in rows[:8]:
        lower = row.text.lower()
        if any(kw in lower for kw in skip_kw):
            continue
        if row.text.strip() and row.text != store_name:
            address_lines.append(row.text)
    if len(address_lines) > 1:
        return ", ".join(address_lines[1:]) \
            if address_lines[0] == store_name else ", ".join(address_lines)
    return ""


# ---------------------------------------------------------------------------
# Invoice number extraction (strict label-first)
# ---------------------------------------------------------------------------

def _find_invoice_number(rows: List[OCRRow]) -> Optional[str]:
    """Extract invoice number ONLY from explicitly labelled fields.

    Pass 1: strict regex (Invoice No, Bill No, GRN, Document No, Receipt No).
    Pass 2: look at the next sibling row if the label row itself has no number.
    No loose digit-scan fallback to avoid returning ORIGINAL FOR RECIPIENT.
    """
    label_keywords = [
        "invoice no", "invoice #", "invoice number", "invoice numter", "invoice",
        "inv no", "inv #", "inv number", "nvotce numter", "nvotce number", "nvotce",
        "invoce no", "invoce number", "bill no", "bill number", "bill #",
        "document no", "document number", "grn", "receipt no", "voucher no",
        "order no", "ref no",
    ]

    # Pass 1: strict regex on each row
    for row in rows:
        match = INVOICE_NUMBER_REGEX.search(row.text)
        if match:
            candidate = match.group(1).strip()
            if not _INVOICE_NUMBER_BLACKLIST.match(candidate) and len(candidate) >= 2:
                return candidate

    # Pass 2: find a row that starts with a label keyword, take value after ":"
    for idx, row in enumerate(rows):
        lower = row.text.lower()
        if not any(kw in lower for kw in label_keywords):
            continue
        # Try to extract the value on the same row after the label
        for kw in label_keywords:
            pos = lower.find(kw)
            if pos == -1:
                continue
            remainder = row.text[pos + len(kw):].strip().lstrip(":- ")
            # First alphanumeric token in remainder
            tokens = re.split(r"\s+", remainder)
            for token in tokens:
                token = token.strip(".,;:")
                if re.match(r"^[A-Z0-9][A-Z0-9\-/]{1,30}$", token, re.IGNORECASE):
                    if not _INVOICE_NUMBER_BLACKLIST.match(token):
                        return token
        # Try next row as value
        if idx + 1 < len(rows):
            next_tokens = _tokenize_row_values(rows[idx + 1].text)
            for token in next_tokens:
                if re.match(r"^[A-Z0-9][A-Z0-9\-/]{1,30}$", token, re.IGNORECASE):
                    if not _INVOICE_NUMBER_BLACKLIST.match(token) and any(ch.isdigit() for ch in token):
                        return token
    return None


# ---------------------------------------------------------------------------
# Invoice date extraction (context-aware)
# ---------------------------------------------------------------------------

def _find_invoice_date(rows: List[OCRRow]) -> Optional[str]:
    """Extract invoice date, prioritising rows that contain an 'invoice date' label."""
    # Pass 1: rows explicitly labelled "invoice date" / "inv date" / "bill date"
    for row in rows:
        lower = row.text.lower()
        if any(kw in lower for kw in ["invoice date", "inv date", "bill date", "date of issue"]):
            if GSTIN_REGEX.search(row.text):
                continue
            date = _extract_date(row.text)
            if date:
                return date
            idx = rows.index(row)
            if idx + 1 < len(rows):
                date = _extract_date(rows[idx + 1].text)
                if date:
                    return date

    # Pass 2: rows labelled "date" (excluding due date)
    for row in rows:
        lower = row.text.lower()
        if "date" in lower and "due" not in lower:
            if GSTIN_REGEX.search(row.text):
                continue
            date = _extract_date(row.text)
            if date:
                return date
            idx = rows.index(row)
            if idx + 1 < len(rows):
                date = _extract_date(rows[idx + 1].text)
                if date:
                    return date

    # Pass 3: scan all rows but skip GSTIN rows
    for row in rows:
        if GSTIN_REGEX.search(row.text):
            continue
        date = _extract_date(row.text)
        if date:
            return date
    return None


# ---------------------------------------------------------------------------
# Payment mode
# ---------------------------------------------------------------------------

def _find_invoice_payment_mode(rows: List[OCRRow]) -> Optional[str]:
    for row in rows:
        lower = row.text.lower()
        if any(keyword in lower for keyword in PAYMENT_KEYWORDS):
            for mode in ["cash", "card", "upi", "net banking", "credit", "debit", "cheque", "bank"]:
                if mode in lower:
                    return mode.title()
            extracted = _extract_value_after_key(row.text, PAYMENT_KEYWORDS)
            if extracted:
                return extracted.title()
    return None


# ---------------------------------------------------------------------------
# Amount finding (grand total, subtotal, GST, discount)
# ---------------------------------------------------------------------------

def _find_amount(rows: List[OCRRow], patterns: Sequence[str], integer: bool = False) -> Optional[float]:
    """Find the numeric value that follows one of the given keyword patterns."""
    for row in rows:
        lower = row.text.lower()
        for pattern in patterns:
            idx = lower.find(pattern)
            if idx != -1:
                remainder = row.text[idx + len(pattern):]
                remainder_nums = _collect_numbers(remainder)
                if remainder_nums:
                    val = remainder_nums[0]
                    return float(int(val)) if integer else val
        # Fallback: pattern found but no number after it → take last number in row
        if any(pattern in lower for pattern in patterns):
            values = _collect_numbers(row.text)
            if values:
                val = values[-1]
                return float(int(val)) if integer else val
    return None


# ---------------------------------------------------------------------------
# Customer helpers
# ---------------------------------------------------------------------------

def _find_customer_name(rows: List[OCRRow]) -> Optional[str]:
    for idx, row in enumerate(rows):
        lower = row.text.lower()
        if any(keyword in lower for keyword in CUSTOMER_KEYWORDS):
            tokens = _tokenize_row_values(row.text)
            tokens = [t for t in tokens if t.lower() not in CUSTOMER_KEYWORDS]
            if tokens:
                return " ".join(tokens)
            if idx + 1 < len(rows):
                return rows[idx + 1].text
    return None


def _find_customer_gstin(rows: List[OCRRow]) -> Optional[str]:
    for idx, row in enumerate(rows):
        lower = row.text.lower()
        if any(keyword in lower for keyword in CUSTOMER_KEYWORDS):
            gstin = _extract_gstin(row.text)
            if gstin:
                return gstin
            if idx + 1 < len(rows):
                return _extract_gstin(rows[idx + 1].text)
    return None


# ---------------------------------------------------------------------------
# Main public entry point
# ---------------------------------------------------------------------------

def extract_invoice_data(ocr_result: Any) -> Dict[str, Any]:
    """Convert raw PaddleOCR output into a structured invoice dict.

    Output schema (unchanged):
    {
        "store":    { name, gstin, address, phone },
        "invoice":  { invoice_number, invoice_date, invoice_time,
                      payment_mode, subtotal, discount, cgst, sgst, igst,
                      grand_total, total_items },
        "customer": { name, phone, gstin },
        "items":    [ { product_name, quantity, unit, unit_price,
                        gst_percent, taxable_amount, total_price } ]
    }
    """
    segments = _flatten_ocr_result(ocr_result)
    rows = _group_segments_into_rows(segments)

    invoice: Dict[str, Any] = {
        "invoice_number": "",
        "invoice_date": "",
        "invoice_time": "",
        "payment_mode": "",
        "subtotal": 0.0,
        "discount": 0.0,
        "cgst": 0.0,
        "sgst": 0.0,
        "igst": 0.0,
        "grand_total": 0.0,
        "total_items": 0,
    }
    store: Dict[str, Any] = {"name": "", "gstin": "", "address": "", "phone": ""}
    customer: Dict[str, Any] = {"name": "", "phone": "", "gstin": ""}

    if rows:
        store["name"] = _pick_store_name(rows)
        store["address"] = _extract_address(rows, store["name"])

    all_text = "\n".join(row.text for row in rows)

    # --- Metadata extraction -------------------------------------------------
    invoice["invoice_number"] = _find_invoice_number(rows) or ""
    invoice["invoice_date"]   = _find_invoice_date(rows) or ""
    invoice["invoice_time"]   = _extract_time(all_text) or ""
    invoice["payment_mode"]   = _find_invoice_payment_mode(rows) or ""

    store["gstin"] = _extract_gstin(all_text) or ""
    customer["gstin"] = _find_customer_gstin(rows) or ""

    phones = _extract_phone_numbers(all_text)
    if phones:
        if len(phones) > 1:
            customer["phone"] = phones[-1]
            store["phone"] = phones[0]
        else:
            store["phone"] = phones[0]

    # --- Financial totals ----------------------------------------------------
    invoice["subtotal"]    = _find_amount(rows, SUBTOTAL_KEYWORDS) or 0.0
    invoice["discount"]    = _find_amount(rows, DISCOUNT_KEYWORDS) or 0.0
    invoice["cgst"]        = _find_amount(rows, CGST_KEYWORDS) or 0.0
    invoice["sgst"]        = _find_amount(rows, SGST_KEYWORDS) or 0.0
    invoice["igst"]        = _find_amount(rows, IGST_KEYWORDS) or 0.0
    invoice["grand_total"] = _find_amount(rows, TOTAL_KEYWORDS) or invoice["subtotal"]
    invoice["total_items"] = int(_find_amount(rows, ["total items", "items"], integer=True) or 0)

    # --- Product items -------------------------------------------------------
    items = _extract_items(rows)
    if invoice["total_items"] == 0:
        invoice["total_items"] = len(items)

    # --- Invoice total validation -------------------------------------------
    # If grand_total is 0 or suspiciously small vs line totals, recompute.
    if items:
        line_total_sum = sum(item.get("total_price", 0.0) for item in items)
        if invoice["grand_total"] == 0.0 and line_total_sum > 0:
            invoice["grand_total"] = round(line_total_sum, 2)
        elif line_total_sum > 0 and invoice["grand_total"] < line_total_sum * 0.1:
            # Grand total is less than 10% of sum of lines — clearly wrong
            invoice["grand_total"] = round(line_total_sum, 2)

    # --- Customer name -------------------------------------------------------
    if not customer["name"]:
        customer["name"] = _find_customer_name(rows) or ""

    return {
        "store": store,
        "invoice": invoice,
        "customer": customer,
        "items": items,
    }
