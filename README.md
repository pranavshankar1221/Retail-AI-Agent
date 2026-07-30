# RetailPilot AI - Autonomous Inventory Processing System



RetailPilot AI is an enterprise-grade, multi-agent autonomous inventory processing platform engineered for retail chains and departmental stores. It automates supplier invoice ingestion, optical character recognition (OCR), vector catalog matching, stock validation, Human-in-the-Loop manager approval, and transactional database updates via the Model Context Protocol (MCP).

---

## System Capabilities

- **Autonomous Ingestion & Multi-Format Parsing**: Automatically ingests and processes invoices in PNG, JPG, JPEG, and PDF formats via file upload or Google Drive sync.
- **Multi-Agent Reasoning (CrewAI)**: Specialized AI agents extract metadata, inspect OCR outputs, perform catalog matching, validate line item math, and construct executive reports.
- **Stateful Orchestration & Breakpoints (LangGraph)**: Manages workflow state transitions with an explicit Human-in-the-Loop (HITL) breakpoint before applying updates to production database tables.
- **Vector Search & Trigram Matching (`pgvector`)**: Combines 768-dimensional vector embeddings with PostgreSQL `pg_trgm` fuzzy matching to map invoice line items to catalog SKUs with low latency.
- **Model Context Protocol (MCP) Ecosystem**: Implements FastMCP clients for database updates, audit logs, invoice ingestion, and Google Calendar event scheduling.
- **Interactive AI Workstation**: Built with React 18 and a dark-themed CSS design system, featuring real-time node progress monitoring, execution logs, staged file attachments, and an Inventory Master explorer.

---

## Tech Stack Breakdown

### Frontend & User Interface
- **Framework**: React 18 (Client-side execution with standalone Babel compilation)
- **Styling**: Vanilla CSS Design System with dark mode aesthetics
- **Components**:
  - **AI Workstation**: Interactive chat interface with Markdown support (`marked.js`), inline SVG iconography, and file attachment handling.
  - **Agent Monitor Panel**: Real-time status tracker for pipeline nodes (`OCR` -> `Extraction` -> `Matching` -> `Validation` -> `Approval` -> `Database` -> `Calendar` -> `Notification`) and system logs.
  - **Inventory Master Dashboard**: Metrics summary, search and filter controls, stock level indicators, and catalog item management.
- **API Client**: Asynchronous HTTP client using standard Fetch API.

### Multi-Agent Framework & Orchestration
- **LangGraph**: State machine engine handling graph state transitions, retries, and Human-in-the-Loop approval breakpoints (`interrupt_before=["apply_postgres_mcp"]`).
- **CrewAI**: Sequential multi-agent framework managing specialized task execution:
  - `Metadata Extractor`: Parses store info, GSTIN, invoice date, and total figures.
  - `OCR Agent`: Extracts individual line item names, quantities, rates, and amounts.
  - `Catalog Matcher`: Matches extracted items against existing catalog SKUs via vector search.
  - `Inventory Validator`: Audits mathematical consistency, tax calculations, and duplicate items.
  - `Update Preparation Agent`: Constructs transactional update payloads.
  - `Executive Summarizer`: Prepares executive summaries for human approval.
- **LLM Integration**: Google Gemini 3.6 Flash / OpenAI GPT models via `langchain-google-genai` and `langchain-openai`.
- **Tracing & Telemetry**: LangSmith integration (`langsmith`).

### OCR & Document Processing
- **OCR Engine**: PaddleOCR / EasyOCR for text extraction from scanned receipts and printed invoices.
- **Document Handling**: PyPDF and Pillow (PIL) for image transformation, PDF page rendering, and text parsing.

### Persistence & Vector Database
- **Database Engine**: PostgreSQL 16
- **Vector Extension**: `pgvector` (`pgvector/pgvector:pg16` Docker image) supporting 768-dimensional vector embeddings and Cosine Distance queries (`<=>`).
- **Fuzzy Search**: PostgreSQL `pg_trgm` extension for trigram similarity matching.
- **ORM & Database Driver**: Async SQLAlchemy 2.0 ORM paired with the `asyncpg` driver.
- **Data Models**: `Product`, `Inventory`, `PurchaseHistory`, `StockHistory`, `AuditLog`, `Store`, `Invoice`, and `InvoiceItem`.

### Model Context Protocol (MCP)
Built using the FastMCP framework:
- **PostgreSQL MCP**: Executes atomic, ACID-compliant database transactions to update stock levels, insert new SKUs, and write immutable audit logs upon manager approval.
- **Google Drive MCP**: Ingests new invoices automatically from monitored Google Drive storage folders.
- **Google Calendar MCP**: Schedules inventory arrival audit events on Google Calendar.

### Backend Infrastructure
- **API Framework**: FastAPI
- **Web Server**: Uvicorn ASGI Server
- **Validation**: Pydantic v2 and `pydantic-settings`
- **Static Asset Serving**: Serves the single-page React application at root path `/`.

---



## Project Structure

```
RetailPilot-AI/
├── app/
│   ├── agents/          # CrewAI Agent definitions & task crews
│   ├── api/             # FastAPI routers & endpoints
│   ├── config/          # Environment configuration & settings
│   ├── database/        # Async SQLAlchemy connection & session setup
│   ├── graph/           # LangGraph workflow nodes, edges, & state definitions
│   ├── mcp/             # Model Context Protocol (FastMCP) clients & handlers
│   ├── models/          # SQLAlchemy ORM models (Product, Inventory, AuditLog)
│   ├── prompts/         # System prompt templates for CrewAI agents
│   ├── schemas/         # Pydantic schemas & API payload definitions
│   ├── services/        # Business logic services (Matching, OCR, Vector search)
│   ├── tools/           # Custom agent tools (Fuzzy matcher, pgvector search)
│   └── utils/           # Logging & error handling utilities
├── frontend/
│   ├── app.jsx          # Single-Page React Application
│   ├── index.html       # Application entrypoint HTML
│   └── style.css        # Vanilla CSS Design System
├── tests/               # Automated unit and integration test suite
├── .env.example         # Template for environment configuration
├── .gitignore           # Git ignore rules
├── docker-compose.yml   # PostgreSQL + pgvector container configuration
├── Dockerfile           # Backend container build specification
├── extractor.py         # OCR text extraction module
├── main.py              # Application entrypoint
├── pyproject.toml       # Project build configuration
└── requirements.txt     # Python dependencies list
```

---

## API Endpoints

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/v1/invoices/upload` | Upload invoice file (PNG/JPG/PDF) and initiate workflow execution |
| `POST` | `/api/v1/invoices/process` | Initiate workflow for a specified server file path |
| `POST` | `/api/v1/invoices/approve/{thread_id}` | Approve or reject a pending workflow execution thread |
| `GET` | `/api/v1/invoices/pending` | Retrieve active workflows awaiting manager approval |
| `GET` | `/api/v1/invoices/state/{thread_id}` | Fetch the current state of a specified workflow thread |
| `GET` | `/api/v1/products` | Retrieve catalog products, stock levels, and supplier data |
| `DELETE`| `/api/v1/products/{product_id}` | Delete a specified product and associated records from the database |
| `GET` | `/api/v1/audit-logs` | Fetch system transaction audit log entries |
| `GET` | `/api/v1/calendar/latest` | Retrieve the latest calendar audit event log |
| `GET` | `/health` | Verify system health status and version |

---

## Setup and Installation

### Pre requisites

- **Python**: Version `3.11` or `3.12`
- **Docker Engine**: Installed and running
- **Google API Credentials**: (Optional) Required for Google Drive and Calendar integration

---

### 1. Environment Configuration

Clone the repository and copy the environment configuration template:

```bash
cp .env.example .env
```

Set the relevant environment variables in `.env`:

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

# Google Services Integration (Optional)
GOOGLE_CALENDAR_ID="primary"
GOOGLE_APPLICATION_CREDENTIALS="credentials.json"
```

---

### 2. Containerized Database Services

Start the PostgreSQL service with the `pgvector` extension:

```bash
docker-compose up -d
```

Verify service status:

```bash
docker ps
```

---

### 3. Dependency Installation

Create and activate a virtual environment, then install required Python packages:

```bash
# Create virtual environment
python -m venv venv

# Activate virtual environment (Windows)
.venv\Scripts\activate

# Activate virtual environment (Linux / macOS)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

---

### 4. Running the Application

Start the FastAPI application server:

```bash
python main.py
```

Alternatively, launch using Uvicorn directly:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Access points once running:
- **Web Application UI**: `http://localhost:8000/`
- **Interactive OpenAPI Docs**: `http://localhost:8000/docs`
- **ReDoc API Documentation**: `http://localhost:8000/redoc`

---

## Testing

Execute the automated test suite using `pytest`:

```bash
pytest -v
```

---

## License

Distributed under the MIT License. See `LICENSE` for details.
