from enum import Enum
from pathlib import Path
from typing import Optional
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class EnvironmentType(str, Enum):
    DEVELOPMENT = "development"
    STAGING = "staging"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """
    Production-ready application settings powered by Pydantic Settings.
    Reads environment variables from system environment and .env file.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False
    )

    # Core Application Settings
    PROJECT_NAME: str = "RetailPilot AI"
    VERSION: str = "1.0.0"
    ENVIRONMENT: EnvironmentType = EnvironmentType.DEVELOPMENT
    DEBUG: bool = False
    LOG_LEVEL: str = Field(default="INFO", description="Logging level (DEBUG, INFO, WARNING, ERROR)")
    SECRET_KEY: SecretStr = Field(
        default=SecretStr("super-secret-default-key-change-in-production-32-chars"),
        description="JWT/Session secret key"
    )

    # Database & Vector DB (PostgreSQL + pgvector)
    POSTGRES_USER: str = Field(default="retailpilot", description="Database user")
    POSTGRES_PASSWORD: SecretStr = Field(default=SecretStr("retailpilot_pass"), description="Database password")
    POSTGRES_HOST: str = Field(default="localhost", description="Database host")
    POSTGRES_PORT: int = Field(default=5432, description="Database port")
    POSTGRES_DB: str = Field(default="retailpilot_db", description="Database name")
    DATABASE_URL: Optional[str] = Field(
        default=None,
        description="Asyncpg database URL. Automatically computed if not explicitly provided."
    )

    # AI & LLM Credentials (Gemini & OpenAI)
    GOOGLE_API_KEY: SecretStr = Field(default=SecretStr(""), description="Google Gemini API Key")
    GEMINI_MODEL: str = Field(default="gemini-2.5-pro", description="Default Gemini model for CrewAI agents")
    GEMINI_VISION_MODEL: str = Field(default="gemini-2.5-pro", description="Multimodal Vision model for OCR")
    USE_LOCAL_OCR_MOCK: bool = Field(default=False, description="Use local mock OCR instead of Gemini Vision for testing")
    OPENAI_API_KEY: Optional[SecretStr] = Field(default=None, description="Optional OpenAI API Key")

    # Vector Embedding Settings
    EMBEDDING_MODEL: str = Field(default="models/text-embedding-004", description="Google Gemini Embedding Model")
    EMBEDDING_DIMENSION: int = Field(default=768, description="Vector dimension for pgvector")

    # Observability & LangSmith Tracing
    LANGCHAIN_TRACING_V2: bool = Field(default=True, description="Enable LangSmith tracing")
    LANGCHAIN_ENDPOINT: str = Field(default="https://api.smith.langchain.com", description="LangSmith endpoint")
    LANGCHAIN_API_KEY: Optional[SecretStr] = Field(default=None, description="LangSmith API Key")
    LANGCHAIN_PROJECT: str = Field(default="RetailPilot-AI", description="LangSmith project name")

    # Model Context Protocol (MCP) Server Integration URLs
    GOOGLE_DRIVE_MCP_URL: str = Field(
        default="http://localhost:8001/mcp",
        description="Google Drive MCP server endpoint"
    )
    POSTGRES_MCP_URL: str = Field(
        default="http://localhost:8002/mcp",
        description="PostgreSQL MCP server endpoint"
    )
    GOOGLE_CALENDAR_MCP_URL: str = Field(
        default="http://localhost:8003/mcp",
        description="Google Calendar MCP server endpoint"
    )

    # Google Workspace Specifics
    GOOGLE_DRIVE_FOLDER_ID: str = Field(default="", description="Target Google Drive folder ID for invoices")
    GOOGLE_CALENDAR_ID: str = Field(default="primary", description="Target Google Calendar ID")
    GOOGLE_OAUTH_CREDENTIALS_PATH: str = Field(default="credentials.json", description="Path to OAuth 2.0 credentials JSON file")
    GOOGLE_TOKEN_FILE: str = Field(default="token.json", description="Path to the saved OAuth token file for Google APIs")


    # File Storage & Downloads
    DOWNLOAD_DIR: Path = Field(
        default=Path("./temp_downloads"),
        description="Directory for temporary invoice file downloads"
    )
    MAX_FILE_SIZE_MB: int = Field(default=25, description="Maximum allowed invoice file size in MB")

    # Product Matching Thresholds
    SIMILARITY_THRESHOLD: float = Field(
        default=0.75,
        description="Minimum similarity score (0.0 to 1.0) to auto-match products"
    )

    @property
    def async_database_url(self) -> str:
        """Constructs and returns the asyncpg database URI if not explicitly set."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        return (
            f"postgresql+asyncpg://{self.POSTGRES_USER}:"
            f"{self.POSTGRES_PASSWORD.get_secret_value()}@"
            f"{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    def setup_directories(self) -> None:
        """Ensures necessary local directories exist."""
        self.DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


# Global singleton settings instance
settings = Settings()
settings.setup_directories()
