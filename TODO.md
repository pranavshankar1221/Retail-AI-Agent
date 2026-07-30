# Plan: Integrate Calendar MCP Tool with LangGraph/CrewAI

## Step 1: Create MCP HTTP Client (`app/tools/calendar_tools.py`)
- [x] Create `CalendarTools` class with direct in-process and MCP client modes
- [x] Add CrewAI `@tool`-decorated function for agent compatibility
- [x] Support both sync (direct) and async (SSE remote) calling patterns

## Step 2: Update tools exports (`app/tools/__init__.py`)
- [x] Export `CalendarTools` and `create_calendar_tool_sync` from the tools package

## Step 3: Register Calendar Tool with CrewAI Agents (`app/agents/inventory_agents.py`)
- [x] Add `create_calendar_tool_sync()` to the summary agent (Agent 6)
- [x] Add `create_calendar_tool_sync()` to the inventory update agent (Agent 5)

## Step 4: Update LangGraph Node 5 (`app/graph/nodes.py`)
- [x] Replace direct `from app.mcp.calendar_mcp import create_inventory_audit_event`
- [x] Use `CalendarTools.create_audit_event()` static method for cleaner abstraction

## Step 5: Add Calendar Audit Event Task (`app/crew/tasks.py`)
- [x] Add `calendar_audit_event_task()` method in RetailPilotTasks
- [x] Task 7 uses the `CreateInventoryAuditEvent` CrewAI tool via summary agent

## Step 6: Update Crew Runner (`app/crew/crew.py`)
- [x] Add Step 7 calendar event creation in the pipeline after summary
- [x] Include `calendar_event` in the return dictionary

## Follow-up:
- [ ] Verify imports work (syntax check)
- [ ] Test the Calendar MCP server is running
- [ ] Test end-to-end workflow

