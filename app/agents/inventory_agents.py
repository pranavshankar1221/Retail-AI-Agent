from typing import Optional, List, Any
from crewai import Agent
from langchain_google_genai import ChatGoogleGenerativeAI
from app.config import settings
from app.tools.calendar_tools import create_calendar_tool_sync
from app.utils.logger import logger


def get_llm():
    """Returns the configured LLM instance for CrewAI agents."""
    if settings.GOOGLE_API_KEY.get_secret_value():
        return ChatGoogleGenerativeAI(
            model=settings.GEMINI_MODEL,
            google_api_key=settings.GOOGLE_API_KEY.get_secret_value(),
            temperature=0.1,
        )
    # Fallback to default model configuration
    return "gemini/gemini-2.5-pro"


class RetailPilotAgents:
    """
    Factory for initializing the 6 specialized CrewAI agents for RetailPilot AI.
    """

    def __init__(self, llm=None):
        self.llm = llm or get_llm()

    def invoice_metadata_agent(self) -> Agent:
        """Agent 1: Extracts top-level invoice header metadata."""
        return Agent(
            role="Senior Invoice Metadata Specialist",
            goal="Accurately extract top-level invoice metadata including Supplier Name, Invoice Number, Invoice Date, GST Number, and Total Amount.",
            backstory=(
                "You are an expert financial auditor specializing in document parsing. You have scanned millions of "
                "b2b supplier invoices and can spot invoice numbers, GST identification codes, vendor names, "
                "and totals instantly, regardless of format anomalies."
            ),
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
        )

    def ocr_agent(self) -> Agent:
        """Agent 2: Extracts every product line item using vision and text extraction."""
        return Agent(
            role="Multimodal Invoice OCR Specialist",
            goal="Extract every single product line item from the invoice into a structured schema including Product Name, Quantity, Unit, Price, Tax, and MRP.",
            backstory=(
                "You are an advanced multimodal computer vision agent. You parse invoice image pages and PDFs with "
                "100% precision, ensuring no single line item, quantity, unit, or tax field is missed or misread."
            ),
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
        )

    def product_matching_agent(self) -> Agent:
        """Agent 3: Matches extracted products against database catalog using fuzzy & pgvector search."""
        return Agent(
            role="Senior Catalog Matching & Search Specialist",
            goal="Match extracted invoice products against the store's inventory database using exact, fuzzy, and pgvector semantic similarity algorithms.",
            backstory=(
                "You are a master of inventory taxonomy and vector search engineering. You evaluate candidate matches "
                "using string ratios and 768-dimensional semantic embeddings, assigning precise confidence scores between 0.0 and 1.0."
            ),
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
        )

    def validation_agent(self) -> Agent:
        """Agent 4: Audits invoice for duplicates, unknown products, price mismatches, and anomalies."""
        return Agent(
            role="Senior Quality Assurance & Audit Agent",
            goal="Identify duplicates, unknown products, quantity/price discrepancies, invalid SKUs, missing fields, and low confidence matches.",
            backstory=(
                "You are a strict inventory compliance auditor. You ensure that stock updates are error-free, "
                "flagging any discrepancy between invoice data and store records before money or stock changes hands."
            ),
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
        )

    def inventory_update_agent(self) -> Agent:
        """Agent 5: Prepares structured inventory update request payload (does NOT modify DB directly)."""
        calendar_tool = create_calendar_tool_sync()
        return Agent(
            role="Inventory Update Preparation Specialist",
            goal="Construct a clean, structured inventory update request payload ready for store manager review. Do NOT touch the database directly.",
            backstory=(
                "You are a logistics stock planner. You organize line item updates into a structured update request "
                "that can be safely held until a human manager grants explicit approval. "
                "You also have the ability to create Google Calendar audit events to record inventory arrivals."
            ),
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
            tools=[calendar_tool],
        )

    def summary_agent(self) -> Agent:
        """Agent 6: Generates executive Markdown processing summary for store managers."""
        calendar_tool = create_calendar_tool_sync()
        return Agent(
            role="Executive Inventory Reporting Specialist",
            goal="Generate a concise, beautifully formatted executive Markdown summary of the processed invoice, detailing items, duplicates, unknown products, and readiness for approval. Also create Google Calendar audit events to record inventory arrivals.",
            backstory=(
                "You are an executive assistant communicating operational intelligence to store owners. "
                "You present technical audit findings in clean, professional markdown that enables instant decision making. "
                "You can also create Google Calendar audit events as a timeline record for inventory arrivals."
            ),
            verbose=True,
            allow_delegation=False,
            llm=self.llm,
            tools=[calendar_tool],
        )
