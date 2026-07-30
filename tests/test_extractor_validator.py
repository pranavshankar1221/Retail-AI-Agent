import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from extractor import extract_invoice_data


def validate_invoice(invoice_data: dict) -> dict:
    errors = []
    inv = invoice_data.get("invoice", {})
    items = invoice_data.get("items", [])
    
    calc_total = sum(i.get("total_price", 0.0) for i in items)
    grand_total = inv.get("grand_total", 0.0)
    
    if grand_total > 0 and abs(calc_total - grand_total) > 1.0:
        errors.append(f"Grand total discrepancy: expected {calc_total}, got {grand_total}")
        
    return {
        "valid": len(errors) == 0,
        "errors": errors
    }


def test_extract_invoice_data_from_paddle_ocr_format():
    ocr_result = [
        [[[10, 10], [400, 10], [400, 40], [10, 40]], ("MYSUPPLIER RETAIL", 0.99)],
        [[[10, 45], [400, 45], [400, 70], [10, 70]], ("123 Main Road, Example City", 0.97)],
        [[[10, 75], [400, 75], [400, 100], [10, 100]], ("Phone: 0987654321", 0.95)],
        [[[10, 105], [400, 105], [400, 130], [10, 130]], ("GSTIN: 27AAACU1234K1ZV", 0.96)],
        [[[10, 135], [400, 135], [400, 160], [10, 160]], ("Invoice No: INV12345 Date: 12/07/2026 Time: 14:30", 0.98)],
        [[[10, 165], [400, 165], [400, 190], [10, 190]], ("Item Qty Rate GST% Taxable Amount Total", 0.94)],
        [[[10, 195], [400, 195], [400, 220], [10, 220]], ("Rice 10 KG 40 5% 400 420", 0.93)],
        [[[10, 225], [400, 225], [400, 250], [10, 250]], ("Subtotal 400 Discount 0 CGST 0 SGST 0 IGST 0 Grand Total 420 Total Items 1", 0.92)],
    ]

    extracted = extract_invoice_data(ocr_result)

    assert extracted["store"]["name"] == "MYSUPPLIER RETAIL"
    assert extracted["store"]["gstin"] == "27AAACU1234K1ZV"
    assert extracted["invoice"]["invoice_number"] == "INV12345"
    assert extracted["invoice"]["invoice_date"] == "12/07/2026"
    assert extracted["invoice"]["invoice_time"] == "14:30"
    assert extracted["invoice"]["grand_total"] == 420.0
    assert extracted["invoice"]["total_items"] == 1
    assert len(extracted["items"]) == 1
    assert extracted["items"][0]["product_name"].lower().startswith("rice")


def test_validate_invoice_successful():
    invoice = {
        "store": {
            "name": "MYSUPPLIER RETAIL",
            "gstin": "27AAACU1234K1ZV",
            "address": "123 Main Road",
            "phone": "0987654321",
        },
        "invoice": {
            "invoice_number": "INV12345",
            "invoice_date": "12/07/2026",
            "invoice_time": "14:30",
            "payment_mode": "Cash",
            "subtotal": 400.0,
            "discount": 0.0,
            "cgst": 10.0,
            "sgst": 10.0,
            "igst": 0.0,
            "grand_total": 420.0,
            "total_items": 1,
        },
        "customer": {
            "name": "",
            "phone": "",
            "gstin": "",
        },
        "items": [
            {
                "product_name": "Rice",
                "quantity": 10,
                "unit": "KG",
                "unit_price": 40.0,
                "gst_percent": 5.0,
                "taxable_amount": 400.0,
                "total_price": 420.0,
            }
        ],
    }

    result = validate_invoice(invoice)
    assert result["valid"] is True
    assert result["errors"] == []


def test_extract_invoice_data_multi_item_bill():
    ocr_result = [
        [[[200, 10], [300, 10], [300, 20], [200, 20]], ("My Company", 0.99)],
        [[[250, 50], [300, 50], [300, 60], [250, 60]], ("Invoice Number : 0001/25-26", 0.98)],
        [[[250, 65], [300, 65], [300, 75], [250, 75]], ("Invoice Date : 05-Aug-25", 0.98)],
        [[[50, 110], [400, 110], [400, 120], [50, 120]], ("Item Description HSN/SAC Qty Unit List Price Disc. Tax% Amount", 0.95)],
        [[[46, 128], [102, 128], [102, 139], [46, 139]], ("Basmati Rice 5kg", 0.95)],
        [[[186, 128], [205, 128], [205, 140], [186, 140]], ("1006", 0.95)],
        [[[236, 128], [257, 128], [257, 140], [236, 140]], ("30.00", 0.95)],
        [[[262, 128], [280, 128], [280, 141], [262, 141]], ("Bags", 0.95)],
        [[[307, 128], [332, 128], [332, 140], [307, 140]], ("400.00", 0.95)],
        [[[382, 128], [401, 128], [401, 140], [382, 140]], ("5.00", 0.95)],
        [[[431, 127], [465, 127], [465, 144], [431, 144]], ("12600.00", 0.95)],
        [[[46, 141], [100, 141], [100, 152], [46, 152]], ("Sunflower Oil 1L", 0.95)],
        [[[186, 141], [205, 141], [205, 153], [186, 153]], ("1512", 0.95)],
        [[[238, 141], [258, 141], [258, 152], [238, 152]], ("3.00", 0.95)],
        [[[264, 142], [279, 142], [279, 152], [264, 152]], ("Pcs.", 0.95)],
        [[[307, 141], [333, 141], [333, 152], [307, 152]], ("180.00", 0.95)],
        [[[382, 141], [401, 141], [401, 153], [382, 153]], ("5.00", 0.95)],
        [[[439, 141], [464, 141], [464, 152], [439, 152]], ("538.65", 0.95)],
        [[[46, 156], [100, 156], [100, 167], [46, 167]], ("Toothpaste 150g", 0.95)],
        [[[186, 156], [205, 156], [205, 168], [186, 168]], ("3306", 0.95)],
        [[[239, 156], [257, 156], [257, 168], [239, 168]], ("1.00", 0.95)],
        [[[264, 156], [279, 156], [279, 168], [264, 168]], ("Pcs.", 0.95)],
        [[[308, 156], [331, 156], [331, 168], [308, 168]], ("100.00", 0.95)],
        [[[382, 156], [403, 156], [403, 168], [382, 168]], ("12.00", 0.95)],
        [[[440, 156], [463, 156], [463, 168], [440, 168]], ("112.00", 0.95)],
        [[[88, 505], [464, 505], [464, 517], [88, 517]], ("Total 13,250.65", 0.95)],
    ]

    extracted = extract_invoice_data(ocr_result)

    assert extracted["invoice"]["invoice_number"] == "0001/25-26"
    assert len(extracted["items"]) == 3
    assert "basmati" in extracted["items"][0]["product_name"].lower()
    assert "sunflower" in extracted["items"][1]["product_name"].lower()
    assert "toothpaste" in extracted["items"][2]["product_name"].lower()
    assert extracted["items"][0]["total_price"] == 12600.0
    assert extracted["items"][1]["total_price"] == 538.65
    assert extracted["items"][2]["total_price"] == 112.0
    assert extracted["invoice"]["grand_total"] == 13250.65
