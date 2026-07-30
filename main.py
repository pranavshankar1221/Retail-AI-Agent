from contextlib import asynccontextmanager
from fastapi import FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.database import init_db
from app.api import router as api_router
from app.utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Application lifespan manager.
    Handles startup database initialization and pgvector extension registration.
    """
    logger.info(f"Starting {settings.PROJECT_NAME} v{settings.VERSION}...")
    try:
        await init_db()
        logger.info("Database and pgvector initialization complete.")
    except Exception as e:
        logger.warning(f"Database init during startup warning (PostgreSQL container may be offline): {e}")
    
    yield

    logger.info(f"Shutting down {settings.PROJECT_NAME}...")


# Create main FastAPI application instance (database tables initialized)
app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description=(
        "RetailPilot AI is an enterprise-grade backend multi-agent autonomous inventory processing system. "
        "It processes supplier invoices via CrewAI, orchestrates stateful Human-in-the-Loop workflows via LangGraph, "
        "enforces semantic product catalog matching via pgvector, and executes transactional updates via FastMCP."
    ),
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)

# Configure CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

from fastapi.staticfiles import StaticFiles
from pathlib import Path

# Register API Router
app.include_router(api_router)

@app.get("/health", status_code=status.HTTP_200_OK, tags=["System Health"])
async def health_check():
    """System health check endpoint."""
    return {
        "status": "healthy",
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT
    }

# Mount Frontend Static UI
frontend_dir = Path(__file__).parent / "frontend"
if frontend_dir.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")



@app.exception_handler(Exception)
async def global_exception_handler(request, exc: Exception):
    """Global unhandled exception handler."""
    logger.error(f"Global unhandled exception on {request.url}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"success": False, "message": "An internal server error occurred.", "error": str(exc)}
    )


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
