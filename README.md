# RetailPilot AI - Autonomous Inventory Processing System

[![Python 3.12](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat&logo=python&logoColor=white)](https://python.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.111+-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![LangGraph](https://img.shields.io/badge/LangGraph-Stateful_Workflow-FF6F61?style=flat&logo=langchain&logoColor=white)](https://langchain-ai.github.io/langgraph/)
[![CrewAI](https://img.shields.io/badge/CrewAI-Multi--Agent-6B46C1?style=flat)](https://crewai.com)
[![PostgreSQL pgvector](https://img.shields.io/badge/PostgreSQL-pgvector_16-4169E1?style=flat&logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)
[![FastMCP](https://img.shields.io/badge/Model_Context_Protocol-FastMCP-000000?style=flat)](https://modelcontextprotocol.io)

**RetailPilot AI** is an enterprise-grade, multi-agent autonomous inventory processing platform designed for departmental stores and retail chains. It automates supplier invoice ingestion, text OCR, semantic product matching, stock validation, Human-in-the-Loop manager approval, and transactional database updates via the Model Context Protocol (MCP).

---

## 🌟 Key System Capabilities

- **Autonomous Ingestion & Multi-Format Parsing**: Automatically monitors Google Drive or accepts direct web uploads for invoices in PNG, JPG, JPEG, and PDF formats.
- **Multi-Agent Reasoning (CrewAI)**: Specialized AI agents extract metadata, perform OCR quality control, run catalog matching, audit item discrepancies, and construct executive summaries.
- **Stateful Workflow & Breakpoints (LangGraph)**: Guarantees deterministic execution flow with an explicit **Human-in-the-Loop (HITL)** approval breakpoint before committing any changes to database tables.
- **768-Dimensional Vector Search (`pgvector`)**: Integrates PostgreSQL vector embeddings with `pg_trgm` fuzzy matching to map raw invoice text to catalog SKUs with sub-second response times.
- **Model Context Protocol (MCP) Ecosystem**: Standardized FastMCP clients for Google Drive, PostgreSQL transactional updates, and Google Calendar audit event creation.
- **Modern AI Workstation UI**: A single-page application built with React 18, featuring real-time agent node status monitoring, terminal execution logs, staged file upload previews, and a full-width Inventory Master catalog explorer.

---

## 🛠️ Complete Tech Stack Breakdown

### 1. Frontend & User Experience
- **Framework**: React 18 (Standalone JSX compilation via Babel CDN)
- **Styling**: Custom Vanilla CSS Design System with dark mode aesthetics (inspired by ChatGPT & Claude Desktop)
- **Components**:
  - **AI Workstation**: Conversation area with markdown rendering (`marked.js`), inline SVG icons, and staged file drop area.
  - **Agent Monitor Panel**: Live status graph for pipeline nodes (`OCR` -> `Extraction` -> `Matching` -> `Validation` -> `Approval` -> `Database` -> `Calendar` -> `Notification`) and terminal log output.
  - **Inventory Master Dashboard**: Real-time catalog summary statistics, search/filter controls (SKU, Category, Supplier), stock level progress bars, and one-click item deletion.
- **Client Protocol**: Asynchronous Fetch API communicating with FastAPI REST endpoints.

### 2. Multi-Agent & Orchestration Engine
- **LangGraph (`v0.1.5+`)**: State machine engine managing node transitions, state persistence, retry strategies, and `interrupt_before=["apply_postgres_mcp"]` breakpoint interrupts.
- **CrewAI (`v0.41.0+`)**: Multi-agent framework executing sequential and hierarchical task crews:
  - `Metadata Extractor`: Extracts supplier name, GSTIN, invoice date, and total amount.
  - `OCR Agent`: Extracts line items, quantities, units, and rates from scanned images/PDFs.
  - `Catalog Matcher`: Performs vector similarity and fuzzy string search against catalog SKUs.
  - `Inventory Validator`: Audits invoice subtotals, tax figures, and duplicate line items.
  - `Update Preparation Agent`: Generates transactional payloads for database insertion.
  - `Executive Summarizer`: Prepares human-readable reports for manager approval.
- **Large Language Models (LLMs)**: Powered by Google Gemini 3.6 Flash / OpenAI GPT models via `langchain-google-genai` and `langchain-openai`.
- **Observability**: Traced via LangSmith (`langsmith`).

### 3. OCR & Document Processing
- **PaddleOCR / EasyOCR**: High-precision optical character recognition for scanned paper bills and thermal printed invoices.
- **PyPDF & Pillow (PIL)**: PDF page rendering, image preprocessing, and metadata extraction.

### 4. Database, Vector Search & ORM
- **Database Engine**: PostgreSQL 16
- **Vector Extension**: `pgvector` (`pgvector/pgvector:pg16` Docker image) supporting 768-dimensional embeddings and Cosine Distance search (`<=>`).
- **Text Search**: `pg_trgm` (trigram matching) for fuzzy product name resolution.
- **ORM & Driver**: SQLAlchemy 2.0 Async ORM with `asyncpg` for high-throughput non-blocking DB operations.
- **Tables**:
  - `products`: Catalog items, pricing, SKUs, and vector embeddings.
  - `inventory`: Current stock levels and reorder thresholds.
  - `purchase_history`: Historical log of supplier line items and rates.
  - `stock_history`: Audit trail of all inventory movement.
  - `audit_logs`: System workflow events and execution traces.
  - `stores`, `invoices`, `invoice_items`: Retail billing data structures.

### 5. Model Context Protocol (MCP) Ecosystem
Built using the **FastMCP** specification:
- **Google Drive MCP (`run_drive_mcp.py`)**: Polls target Google Drive invoice folders and downloads new receipts.
- **PostgreSQL MCP (`run_postgres_mcp.py`)**: Executes ACID transactions to create new SKUs, update existing stock quantities, and write audit logs upon manager approval.
- **Google Calendar MCP (`run_calendar_mcp.py`)**: Schedules automated stock arrival calendar events on Google Calendar for audit logging.

### 6. Backend API & Web Server
- **Framework**: FastAPI (`0.111.0+`)
- **Server**: Uvicorn ASGI Server (`0.30.0+`) with reloading support.
- **Data Validation**: Pydantic v2 & `pydantic-settings`.
- **Static Mounting**: Serves the frontend single-page application at root `/`.

---

## 📐 System Architecture Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as Store Manager / User
    participant Frontend as React UI
    participant API as FastAPI Backend
    participant Graph as LangGraph Workflow
    participant Agents as CrewAI Agents
    participant DB as PostgreSQL (pgvector)
    participant MCP as FastMCP Services
    participant Cal as Google Calendar API

    User->>Frontend: Upload Invoice (PNG/JPG/PDF)
    Frontend->>API: POST /api/v1/invoices/upload
    API->>Graph: Initialize Thread & State
    Graph->>Agents: Step 1: PaddleOCR Text Extraction
    Graph->>Agents: Step 2: Metadata & Line Item Extraction
    Graph->>DB: Step 3: pgvector Cosine Search & Catalog Match
    Graph->>Agents: Step 4: Validate Subtotals & Quantities
    Graph-->>API: Breakpoint Reached: HITL Approval Required
    API-->>Frontend: Return Pending Approval Summary & Matched Items
    User->>Frontend: Click "Approve Invoice"
    Frontend->>API: POST /api/v1/invoices/approve/{thread_id}
    API->>Graph: Resume Execution with Approved State
    Graph->>MCP: Step 5: Execute PostgreSQL MCP Transaction
    MCP->>DB: Commit Stock Updates & Audit Logs
    Graph->>MCP: Step 6: Trigger Calendar MCP Audit Event
    MCP->>Cal: Create Google Calendar Event
    Graph-->>API: Return Final Processing Result
    API-->>Frontend: Display Completed Status & Refresh Inventory UI
```

---

## 📁 Clean Architecture Directory Structure

```
RetailPilot-AI/
├── app/
│   ├── agents/          # CrewAI Agent definitions & task crews
│   ├── api/             # FastAPI routers & endpoints
│   ├── config/          # Pydantic environment & project settings
│   ├── database/        # Async SQLAlchemy engine, sessions & init scripts
│   ├── graph/           # LangGraph workflow nodes, edges, and state definitions
│   ├── mcp/             # Model Context Protocol (FastMCP) clients & servers
│   ├── models/          # SQLAlchemy 2.0 ORM models (Product, Inventory, AuditLog)
│   ├── prompts/         # System prompt templates for CrewAI agents
│   ├── schemas/         # Pydantic data schemas & API payloads
│   ├── services/        # Business logic services (Matching, OCR, Vector search)
│   ├── tools/           # Custom agent tools (Fuzzy matcher, pgvector search)
│   └── utils/           # Structured logging & custom exception handlers
├── frontend/
│   ├── app.jsx          # Single-Page React Application (Workstation & Explorer)
│   ├── index.html       # HTML root entrypoint
│   └── style.css        # Vanilla CSS Design System (ChatGPT/Claude dark theme)
├── tests/               # Pytest automated unit and integration tests
├── .env.example         # Template for environment configuration variables
├── .gitignore           # Production Git ignore rules
├── docker-compose.yml   # Docker Compose for PostgreSQL + pgvector
├── Dockerfile           # Backend container build instructions
├── extractor.py         # OCR & regex text extraction module
├── main.py              # Main FastAPI Application entrypoint
├── pyproject.toml       # Project metadata & build tool configuration
└── requirements.txt     # Python dependencies manifest
```

---

## 🌐 API Reference

| Method | Endpoint | Summary |
| :--- | :--- | :--- |
| `POST` | `/api/v1/invoices/upload` | Upload invoice file (PNG/JPG/PDF) and trigger LangGraph processing pipeline |
| `POST` | `/api/v1/invoices/process` | Trigger pipeline for a server-side file path |
| `POST` | `/api/v1/invoices/approve/{thread_id}` | Resume workflow after HITL approval to commit DB updates |
| `GET` | `/api/v1/invoices/pending` | List active processing threads waiting for manager approval |
| `GET` | `/api/v1/invoices/state/{thread_id}` | Query full LangGraph state for a thread |
| `GET` | `/api/v1/products` | Retrieve product catalog, current stock levels, and supplier info |
| `DELETE`| `/api/v1/products/{product_id}` | Delete a product and its associated inventory records from PostgreSQL |
| `GET` | `/api/v1/audit-logs` | Retrieve immutable system transaction audit logs |
| `GET` | `/api/v1/calendar/latest` | Fetch the latest Google Calendar audit event record |
| `GET` | `/health` | System health check and version status |

---

## 🚀 Getting Started

### Prerequisites

- **Python**: Version `3.11` or `3.12` installed
- **Docker & Docker Compose**: For running PostgreSQL with the `pgvector` extension
- **Google Cloud API Key / OAuth Credentials**: (Optional) For Google Drive & Calendar MCP integration

---

### Step 1: Environment Setup

Clone the repository and create your `.env` configuration file:

```bash
cp .env.example .env
```

Configure your environment variables inside `.env`:

```env
PROJECT_NAME="RetailPilot AI"
VERSION="1.0.0"
ENVIRONMENT="development"

# PostgreSQL Database Configuration
DATABASE_URL="postgresql+asyncpg://retailpilot:retailpilot_pass@localhost:5432/retailpilot_db"
POSTGRES_USER="retailpilot"
POSTGRES_PASSWORD="retailpilot_pass"
POSTGRES_DB="retailpilot_db"

# LLM API Keys
GEMINI_API_KEY="your-google-gemini-api-key"
OPENAI_API_KEY="your-openai-api-key"

# Google MCP Integration (Optional)
GOOGLE_CALENDAR_ID="primary"
GOOGLE_APPLICATION_CREDENTIALS="credentials.json"
```

---

### Step 2: Start PostgreSQL with `pgvector`

Launch the PostgreSQL container using Docker Compose:

```bash
docker-compose up -d
```

Verify that the database container is running and healthy:

```bash
docker ps
```

---

### Step 3: Install Dependencies

Create a virtual environment and install the required packages:

```bash
# Create virtual environment
python -m venv venv

# Activate on Windows:
.venv\Scripts\activate
# Activate on Linux/macOS:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### Step 4: Run the Application Server

Start the FastAPI application server using `main.py` or `uvicorn`:

```bash
python main.py
```
*or*
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Once running:
- **Web Workstation & Dashboard UI**: Open `http://localhost:8000/` in your browser.
- **Swagger Interactive API Docs**: Open `http://localhost:8000/docs`.
- **ReDoc API Documentation**: Open `http://localhost:8000/redoc`.

---

## 🔌 Running MCP Services

You can launch Model Context Protocol (MCP) clients independently:

```bash
# Launch PostgreSQL Transactional MCP
python run_postgres_mcp.py

# Launch Google Drive Ingestion MCP
python run_drive_mcp.py

# Launch Google Calendar Audit MCP
python run_calendar_mcp.py
```

---

## 🧪 Testing & Verification

Run the automated test suite using `pytest`:

```bash
pytest -v
```

Inspect database state directly from the terminal at any time:

```bash
python show_db_terminal.py
```

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
