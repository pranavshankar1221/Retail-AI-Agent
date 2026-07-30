"""
Calendar Tools for CrewAI Agents and LangGraph Nodes.

Provides CrewAI-compatible `@tool` wrappers around the Google Calendar
FastMCP server's `create_inventory_audit_event` function.

Two connection modes are supported:
  1. **Direct (in-process)**: Calls the Python function directly
     (default).  Suitable when the Calendar MCP server is not running
     as a separate process.
  2. **MCP Client (remote)**: Connects to the Calendar FastMCP server
     over SSE/HTTP for true MCP protocol communication.

The CrewAI agents use this tool to autonomously create audit timeline
entries on Google Calendar whenever an inventory update is committed.
"""
from typing import Optional, Dict, Any
from datetime import datetime

# ---------------------------------------------------------------------------
# MCP Client imports (graceful fallback if not installed)
# ---------------------------------------------------------------------------
try:
    from mcp.client.sse import sse_client
    from mcp.client.session import ClientSession
    MCP_CLIENT_AVAILABLE = True
except ImportError:
    MCP_CLIENT_AVAILABLE = False

try:
    from crewai.tools import tool
    CREWAI_TOOL_AVAILABLE = True
except ImportError:
    CREWAI_TOOL_AVAILABLE = False

from app.config import settings
from app.utils.logger import logger


# ===================================================================
#  Direct (in-process) Calendar Tool
# ===================================================================
def _create_audit_event_direct(
    supplier_name: str,
    invoice_number: str,
    received_date: str,
    number_of_products: int,
    additional_notes: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Creates a Google Calendar audit event by calling the shared Python
    function **in-process** (no HTTP round-trip).

    This is the default mode used when the Calendar MCP server is *not*
    running as a separate process.
    """
    from app.mcp.calendar_mcp import create_inventory_audit_event

    logger.info("[CalendarTools] Creating audit event via direct in-process call")
    try:
        # The shared function is async — we need a sync wrapper for CrewAI.
        import asyncio
        result = asyncio.run(
            create_inventory_audit_event(
                supplier_name=supplier_name,
                invoice_number=invoice_number,
                received_date=received_date,
                number_of_products=number_of_products,
                additional_notes=additional_notes,
            )
        )
        logger.info(
            f"[CalendarTools] Direct call succeeded: {result.get('event_title')} "
            f"(status={result.get('status')})"
        )
        return result
    except Exception as e:
        logger.error(f"[CalendarTools] Direct call failed: {e}")
        return {
            "status": "FAILED",
            "error": str(e),
            "event_title": f"Inventory Arrival: {supplier_name} ({invoice_number})",
        }


# ===================================================================
#  MCP Client (remote) Calendar Tool
# ===================================================================
async def _call_calendar_mcp_via_sse(
    supplier_name: str,
    invoice_number: str,
    received_date: str,
    number_of_products: int,
    additional_notes: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Connects to the Calendar FastMCP server over SSE at
    ``http://{host}:{port}/sse`` and invokes the
    ``create_inventory_audit_event`` tool remotely.

    Requires the Calendar MCP server to be running with SSE transport
    (e.g. ``calendar_mcp.run(transport="sse", port=8003)``).
    """
    if not MCP_CLIENT_AVAILABLE:
        raise RuntimeError(
            "MCP client libraries not installed. "
            "Install 'mcp' package to use SSE-based remote Calendar tool."
        )

    host = "localhost"
    port = 8003  # Calendar MCP default port
    sse_url = f"http://{host}:{port}/sse"

    logger.info(f"[CalendarTools] Connecting to Calendar MCP at {sse_url}")

    async with sse_client(url=sse_url) as (read_stream, write_stream):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.call_tool(
                name="create_inventory_audit_event",
                arguments={
                    "supplier_name": supplier_name,
                    "invoice_number": invoice_number,
                    "received_date": received_date,
                    "number_of_products": number_of_products,
                    "additional_notes": additional_notes,
                },
            )

            logger.info(
                f"[CalendarTools] MCP remote call result: "
                f"isError={result.isError}, content={len(result.content)} items"
            )

            # Parse the CallToolResult content
            if result.content:
                text_content = result.content[0].text if hasattr(result.content[0], "text") else str(result.content[0])
                try:
                    import json
                    return json.loads(text_content)
                except (json.JSONDecodeError, TypeError):
                    return {"status": "SUCCESS", "raw_response": text_content}

            return {"status": "SUCCESS", "event_title": f"Inventory Arrival: {supplier_name} ({invoice_number})"}


# ===================================================================
#  CrewAI-compatible @tool functions
# ===================================================================
# The CrewAI @tool decorator supports both sync and async functions.
# Since our underlying implementation is async, we provide separate
# sync and async tool wrappers.

def create_calendar_tool_sync() -> Any:
    """
    Returns a **sync** CrewAI ``@tool``-decorated function that
    creates a Google Calendar audit event via a **direct in-process**
    call.

    Usage in a CrewAI agent::

        from app.tools.calendar_tools import create_calendar_tool_sync
        agent = Agent(tools=[create_calendar_tool_sync()])
    """
    if not CREWAI_TOOL_AVAILABLE:
        logger.warning("[CalendarTools] CrewAI not installed. Returning raw function.")

    @tool("CreateInventoryAuditEvent")
    def create_inventory_audit_event_tool(
        supplier_name: str,
        invoice_number: str,
        received_date: str,
        number_of_products: int,
        additional_notes: Optional[str] = None,
    ) -> str:
        """
        Creates a Google Calendar audit timeline event recording an
        inventory arrival transaction.

        Use this tool whenever an inventory update has been processed
        and committed.  It logs a structured event on the store's
        Google Calendar for audit trail purposes.

        Args:
            supplier_name: Name of the supplier/vendor.
            invoice_number: Invoice number of the processed invoice.
            received_date: Date the inventory was received (YYYY-MM-DD).
            number_of_products: Number of unique product line items processed.
            additional_notes: Optional notes or comments from the store manager.

        Returns:
            JSON string containing the created event details
            (event_id, event_title, status, html_link, etc.).
        """
        result = _create_audit_event_direct(
            supplier_name=supplier_name,
            invoice_number=invoice_number,
            received_date=received_date,
            number_of_products=number_of_products,
            additional_notes=additional_notes,
        )
        import json
        return json.dumps(result, indent=2)

    return create_inventory_audit_event_tool


async def create_calendar_tool_async() -> Any:
    """
    Returns an **async** CrewAI ``@tool``-decorated function that
    creates a Google Calendar audit event.

    This variant uses the MCP client to connect to the Calendar MCP
    server over SSE (remote).  Requires the Calendar server to be
    running separately.
    """
    if not CREWAI_TOOL_AVAILABLE:
        logger.warning("[CalendarTools] CrewAI not installed. Returning raw function.")

    @tool("CreateInventoryAuditEvent")
    async def create_inventory_audit_event_tool(
        supplier_name: str,
        invoice_number: str,
        received_date: str,
        number_of_products: int,
        additional_notes: Optional[str] = None,
    ) -> str:
        """
        Creates a Google Calendar audit timeline event via the
        Calendar FastMCP server (remote SSE call).

        Use this tool whenever an inventory update has been processed
        and committed, to log an audit trail entry on Google Calendar.

        Args:
            supplier_name: Name of the supplier/vendor.
            invoice_number: Invoice number of the processed invoice.
            received_date: Date the inventory was received (YYYY-MM-DD).
            number_of_products: Number of unique product line items processed.
            additional_notes: Optional notes or comments from the store manager.

        Returns:
            JSON string containing the created event details
            (event_id, event_title, status, html_link, etc.).
        """
        result = await _call_calendar_mcp_via_sse(
            supplier_name=supplier_name,
            invoice_number=invoice_number,
            received_date=received_date,
            number_of_products=number_of_products,
            additional_notes=additional_notes,
        )
        import json
        return json.dumps(result, indent=2)

    return create_inventory_audit_event_tool


# ---------------------------------------------------------------------------
# CalendarTools class — convenience wrapper for direct use in LangGraph nodes
# ---------------------------------------------------------------------------
class CalendarTools:
    """
    Utility class providing calendar event creation for both LangGraph
    nodes and CrewAI agents.

    The default mode uses **direct (in-process)** calls to the shared
    Python function (no separate MCP server required).
    """

    def __init__(self, use_mcp_client: bool = False):
        """
        Args:
            use_mcp_client: If ``True``, connects to the Calendar MCP
                server over SSE/HTTP for true remote protocol calls.
                Requires the server to be running separately.
        """
        self._use_mcp_client = use_mcp_client

    @staticmethod
    async def create_audit_event(
        supplier_name: str,
        invoice_number: str,
        received_date: str,
        number_of_products: int,
        additional_notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Creates a Google Calendar audit event.

        This is a **static async** method suitable for direct use in
        LangGraph nodes (e.g. Node 5).  It calls the Python function
        directly in-process.
        """
        from app.mcp.calendar_mcp import create_inventory_audit_event

        return await create_inventory_audit_event(
            supplier_name=supplier_name,
            invoice_number=invoice_number,
            received_date=received_date,
            number_of_products=number_of_products,
            additional_notes=additional_notes,
        )

    async def create_audit_event_via_mcp(
        self,
        supplier_name: str,
        invoice_number: str,
        received_date: str,
        number_of_products: int,
        additional_notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Creates a Google Calendar audit event via the remote MCP server
        (SSE transport).

        Requires the Calendar MCP server to be running with SSE transport.
        """
        return await _call_calendar_mcp_via_sse(
            supplier_name=supplier_name,
            invoice_number=invoice_number,
            received_date=received_date,
            number_of_products=number_of_products,
            additional_notes=additional_notes,
        )

