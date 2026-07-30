"""MCP package exports powered by FastMCP framework."""
from app.mcp.drive_mcp import drive_mcp, list_invoice_files, fetch_latest_invoice, download_invoice
from app.mcp.postgres_mcp import postgres_mcp, execute_transactional_inventory_update
from app.mcp.calendar_mcp import calendar_mcp, create_inventory_audit_event

__all__ = [
    "drive_mcp",
    "postgres_mcp",
    "calendar_mcp",
    "list_invoice_files",
    "fetch_latest_invoice",
    "download_invoice",
    "execute_transactional_inventory_update",
    "create_inventory_audit_event",
]
