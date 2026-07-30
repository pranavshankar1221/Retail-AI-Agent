from langgraph.graph import END
from app.graph.state import RetailPilotState
from app.utils.logger import logger


def approval_router(state: RetailPilotState) -> str:
    """
    Conditional Edge Router: Directs workflow based on Human Approval decision.
    """
    status = state.get("approval_status", "PENDING")
    wf_status = state.get("workflow_status", "")

    logger.info(f"[LangGraph Router: Approval] Evaluated approval_status='{status}', workflow_status='{wf_status}'")

    if status == "APPROVED" or wf_status == "APPROVED":
        return "apply_inventory_updates_mcp_node"
    elif status == "REJECTED" or wf_status == "REJECTED":
        logger.info("[LangGraph Router: Approval] Workflow rejected by store manager. Ending execution.")
        return "end_workflow"
    else:
        return "human_approval_node"


def failure_recovery_router(state: RetailPilotState) -> str:
    """
    Conditional Edge Router: Evaluates node failure state and routes to retry or end.
    """
    wf_status = state.get("workflow_status", "")
    retries = state.get("retry_count", 0)
    max_retries = state.get("max_retries", 3)

    logger.info(f"[LangGraph Router: Failure] Evaluated status='{wf_status}', retries={retries}/{max_retries}")

    if wf_status == "FAILED":
        if retries < max_retries:
            return "handle_failure_or_retry_node"
        return "end_workflow"
    elif wf_status == "RETRYING":
        return "execute_crew_processing_node"
    
    return "continue"
