import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def build_initial_state(invoice_path: str = None, use_mock_ocr: bool = False) -> dict:
    state = {
        "use_mock_ocr": use_mock_ocr,
        "workflow_status": "DETECTED",
        "retry_count": 0,
        "max_retries": 3,
        "error_logs": [],
        "approval_status": "APPROVED",
        "human_comments": "Auto-approved end-to-end test",
        "manager_override_quantities": {}
    }
    if invoice_path:
        state["invoice_file_path"] = invoice_path
    return state


def test_build_initial_state_auto_approves_for_end_to_end_run():
    invoice_path = str(Path("temp_downloads/bill.jpg").absolute())

    state = build_initial_state(invoice_path)

    assert state["invoice_file_path"] == invoice_path
    assert state["approval_status"] == "APPROVED"
    assert state["human_comments"] == "Auto-approved end-to-end test"

