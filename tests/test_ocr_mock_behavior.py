import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.tools.ocr_tools import OCRTools
from app.config import settings


def test_real_ocr_failure_raises_instead_of_faking_data(monkeypatch, tmp_path):
    image_path = tmp_path / "invoice.jpg"
    image_path.write_bytes(b"not-a-real-image")

    class DummyOCR:
        def __init__(self, *args, **kwargs):
            pass

        def ocr(self, *args, **kwargs):
            raise RuntimeError("simulated OCR failure")

    monkeypatch.setattr(settings, "USE_LOCAL_OCR_MOCK", False)
    monkeypatch.setattr("paddleocr.PaddleOCR", DummyOCR)

    async def run_case():
        tool = OCRTools()
        return await tool.process_invoice_file(image_path, use_mock=False)

    try:
        asyncio.run(run_case())
    except RuntimeError as exc:
        # PaddleOCR wrapper raises "PaddleOCR failed for..." wrapping the inner exception
        assert "simulated OCR failure" in str(exc)
    else:
        raise AssertionError("Expected OCR failure to raise an exception")
