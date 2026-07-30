from typing import Optional, Dict, Any
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from app.graph.state import RetailPilotState
from app.graph.nodes import (
    detect_and_download_invoice_node,
    execute_crew_processing_node,
    human_approval_node,
    apply_inventory_updates_mcp_node,
    create_calendar_event_mcp_node,
    send_notification_node,
    handle_failure_or_retry_node,
)
from app.graph.edges import approval_router, failure_recovery_router
from app.utils.logger import logger


def build_retailpilot_graph() -> StateGraph:
    """
    Constructs the RetailPilot AI LangGraph workflow state machine.
    """
    logger.info("[LangGraph] Building RetailPilot state graph...")
    builder = StateGraph(RetailPilotState)

    # 1. Add All Nodes
    builder.add_node("detect_and_download", detect_and_download_invoice_node)
    builder.add_node("execute_crew", execute_crew_processing_node)
    builder.add_node("human_approval", human_approval_node)
    builder.add_node("apply_postgres_mcp", apply_inventory_updates_mcp_node)
    builder.add_node("create_calendar_mcp", create_calendar_event_mcp_node)
    builder.add_node("send_notification", send_notification_node)
    builder.add_node("handle_failure_retry", handle_failure_or_retry_node)

    # 2. Set Entry Point
    builder.set_entry_point("detect_and_download")

    # 3. Add Edges & Transitions
    builder.add_edge("detect_and_download", "execute_crew")
    builder.add_edge("execute_crew", "human_approval")

    # Conditional Routing after Human Approval Checkpoint
    builder.add_conditional_edges(
        "human_approval",
        approval_router,
        {
            "apply_inventory_updates_mcp_node": "apply_postgres_mcp",
            "end_workflow": END,
            "human_approval_node": "human_approval",
        }
    )

    # Post-Approval Execution Chain
    builder.add_edge("apply_postgres_mcp", "create_calendar_mcp")
    builder.add_edge("create_calendar_mcp", "send_notification")
    builder.add_edge("send_notification", END)

    # Retry Loop Edge
    builder.add_edge("handle_failure_retry", "execute_crew")

    return builder


# Global Memory Checkpointer for Human-in-the-Loop Pause & Resume
memory_checkpointer = MemorySaver()

# Compile executable LangGraph application with breakpoint before DB mutation
compiled_retailpilot_graph = build_retailpilot_graph().compile(
    checkpointer=memory_checkpointer,
    interrupt_before=["human_approval"]  # Human-in-the-Loop breakpoint
)
