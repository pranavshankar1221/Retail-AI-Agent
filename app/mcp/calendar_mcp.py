import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from pathlib import Path
from mcp.server.fastmcp import FastMCP
from app.config import settings
from app.utils.logger import logger

# Google Calendar API imports (graceful fallback if SDK not installed)
try:
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    GOOGLE_CALENDAR_SDK_AVAILABLE = True
except ImportError:
    GOOGLE_CALENDAR_SDK_AVAILABLE = False

SCOPES = ['https://www.googleapis.com/auth/calendar']

# Initialize FastMCP Server for Google Calendar
calendar_mcp = FastMCP("GoogleCalendarMCP")


def _get_calendar_service():
    """Authenticate and return Google Calendar API v3 service."""
    if not GOOGLE_CALENDAR_SDK_AVAILABLE:
        logger.warning("[Calendar] Google API client libraries not installed (google-api-python-client / google-auth-oauthlib).")
        return None

    creds = None
    token_path = Path("token.json")
    credentials_path = Path(settings.GOOGLE_OAUTH_CREDENTIALS_PATH)

    if token_path.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(token_path), SCOPES)
        except Exception as e:
            logger.warning(f"[Calendar] Error loading existing token.json: {e}")

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                logger.warning(f"[Calendar] Failed to refresh OAuth token: {e}")
                creds = None
        if not creds:
            if not credentials_path.exists():
                logger.warning(f"[Calendar] Credentials file not found at '{credentials_path.absolute()}'. Place your OAuth client secret JSON there.")
                return None
            try:
                flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
                creds = flow.run_local_server(port=0)
                with open(str(token_path), "w") as token_file:
                    token_file.write(creds.to_json())
                logger.info("[Calendar] OAuth token saved to token.json")
            except Exception as e:
                logger.error(f"[Calendar] OAuth authentication flow failed: {e}")
                return None

    try:
        service = build("calendar", "v3", credentials=creds)
        return service
    except Exception as e:
        logger.error(f"[Calendar] Failed to build Google Calendar service: {e}")
        return None


async def create_inventory_audit_event(
    supplier_name: str,
    invoice_number: str,
    received_date: str,
    number_of_products: int,
    additional_notes: Optional[str] = None
) -> Dict[str, Any]:
    """
    Creates an audit event entry on Google Calendar detailing inventory arrival.
    If OAuth credentials are set up, creates a real event in Google Calendar.
    Otherwise, logs and returns a local audit record.
    """
    title = f"Inventory Arrival: {supplier_name} ({invoice_number})"
    description = (
        f"Audit Timeline Entry for RetailPilot AI\n"
        f"----------------------------------------\n"
        f"Supplier: {supplier_name}\n"
        f"Invoice Number: {invoice_number}\n"
        f"Received Date: {received_date}\n"
        f"Number of Products Processed: {number_of_products}\n"
        f"Notes: {additional_notes or 'None'}\n"
        f"Processed Timestamp: {datetime.utcnow().isoformat()}"
    )

    logger.info(f"[Calendar] Creating audit event: '{title}'")

    service = _get_calendar_service()
    if service:
        try:
            try:
                start_dt = datetime.strptime(received_date, "%Y-%m-%d")
            except Exception:
                start_dt = datetime.utcnow()
            
            end_dt = start_dt + timedelta(hours=1)
            calendar_id = settings.GOOGLE_CALENDAR_ID

            event_body = {
                'summary': title,
                'description': description,
                'start': {
                    'dateTime': start_dt.isoformat() + 'Z',
                    'timeZone': 'UTC',
                },
                'end': {
                    'dateTime': end_dt.isoformat() + 'Z',
                    'timeZone': 'UTC',
                },
            }

            created_event = service.events().insert(calendarId=calendar_id, body=event_body).execute()
            event_id = created_event.get('id')
            html_link = created_event.get('htmlLink', '')
            logger.info(f"[Calendar] Real Google Calendar event created successfully! ID: {event_id}, Link: {html_link}")

            return {
                "event_id": event_id,
                "event_title": title,
                "supplier": supplier_name,
                "invoice_number": invoice_number,
                "received_date": received_date,
                "number_of_products": number_of_products,
                "description": description,
                "status": "CREATED",
                "html_link": html_link,
                "created_at": datetime.utcnow().isoformat()
            }
        except Exception as e:
            logger.error(f"[Calendar] Failed to insert event into Google Calendar: {e}")

    # Fallback to local audit log if API client is not configured or fails
    event_id = f"evt-{int(datetime.utcnow().timestamp())}-{hash(invoice_number) % 10000}"
    return {
        "event_id": event_id,
        "event_title": title,
        "supplier": supplier_name,
        "invoice_number": invoice_number,
        "received_date": received_date,
        "number_of_products": number_of_products,
        "description": description,
        "status": "LOCAL_MOCK_CREATED",
        "created_at": datetime.utcnow().isoformat()
    }


# Register as FastMCP tool for when the HTTP server is running
calendar_mcp.tool()(create_inventory_audit_event)

