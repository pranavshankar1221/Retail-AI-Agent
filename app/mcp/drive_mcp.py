import io
from pathlib import Path
from typing import Dict, Any, List, Optional

from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

from mcp.server.fastmcp import FastMCP

from app.config import settings
from app.utils.logger import logger

drive_mcp = FastMCP("GoogleDriveMCP")


# ------------------------------------------------------------
# Build Google Drive Service
# ------------------------------------------------------------
def get_drive_service():
    creds = Credentials.from_authorized_user_file(
        settings.GOOGLE_TOKEN_FILE,
        ["https://www.googleapis.com/auth/drive.readonly"],
    )

    return build("drive", "v3", credentials=creds)


# ------------------------------------------------------------
# List all invoice files from Google Drive Folder
# ------------------------------------------------------------
@drive_mcp.tool()
async def list_invoice_files(
    folder_id: Optional[str] = None,
) -> List[Dict[str, Any]]:

    folder_id = folder_id or settings.GOOGLE_DRIVE_FOLDER_ID

    logger.info(f"[FastMCP:Drive] Reading Google Drive Folder : {folder_id}")

    service = get_drive_service()

    query = (
        f"'{folder_id}' in parents "
        "and trashed = false "
        "and (mimeType='application/pdf' "
        "or mimeType contains 'image/')"
    )

    response = (
        service.files()
        .list(
            q=query,
            orderBy="createdTime desc",
            fields="files(id,name,createdTime,mimeType)",
        )
        .execute()
    )

    return response.get("files", [])


# ------------------------------------------------------------
# Fetch latest invoice
# ------------------------------------------------------------
@drive_mcp.tool()
async def fetch_latest_invoice(
    folder_id: Optional[str] = None,
) -> Dict[str, Any]:

    files = await list_invoice_files(folder_id)

    if not files:
        raise FileNotFoundError(
            "No invoice files found in Google Drive."
        )

    latest = files[0]

    logger.info(
        f"[FastMCP:Drive] Latest invoice : {latest['name']}"
    )

    return latest


# ------------------------------------------------------------
# Download invoice from Google Drive
# ------------------------------------------------------------
@drive_mcp.tool()
async def download_invoice(
    file_id: str,
    destination_name: Optional[str] = None,
) -> str:

    service = get_drive_service()

    metadata = (
        service.files()
        .get(fileId=file_id, fields="name")
        .execute()
    )

    filename = destination_name or metadata["name"]

    download_path = settings.DOWNLOAD_DIR / filename

    request = service.files().get_media(fileId=file_id)

    fh = io.BytesIO()

    downloader = MediaIoBaseDownload(fh, request)

    done = False

    while not done:
        status, done = downloader.next_chunk()

        if status:
            logger.info(
                f"[FastMCP:Drive] Download Progress : "
                f"{int(status.progress() * 100)}%"
            )

    download_path.write_bytes(fh.getvalue())

    logger.info(
        f"[FastMCP:Drive] Downloaded : {download_path}"
    )

    return str(download_path.absolute())