from datetime import datetime
from app.schemas.summary import NotificationSchema
from app.utils.logger import logger


class NotificationTools:
    """
    Service tool for formatting and dispatching operational system notifications.
    """

    def generate_inventory_updated_notification(
        self,
        invoice_number: str,
        products_added_count: int,
        unknown_products_count: int,
        duplicates_count: int,
        is_already_processed: bool = False,
        reason: str = ""
    ) -> NotificationSchema:
        """
        Creates and formats the operational notification for invoice processing.
        Handles both newly committed updates and duplicate / already processed invoices.
        """
        timestamp = datetime.utcnow()
        if is_already_processed:
            title = "Invoice Already Processed"
            message = (
                f"Invoice #{invoice_number} has already been processed.\n"
                f"No inventory changes were made.\n"
                f"• Products Added/Updated: {products_added_count}\n"
                f"• Reason: {reason or 'Duplicate invoice detected.'}\n"
                f"• Timestamp: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"
            )
        else:
            title = "Inventory Updated Successfully"
            message = (
                f"Invoice #{invoice_number} successfully processed and updated in inventory database.\n"
                f"• Products Added/Updated: {products_added_count}\n"
                f"• Unknown Products Created: {unknown_products_count}\n"
                f"• Duplicates Flagged: {duplicates_count}\n"
                f"• Timestamp: {timestamp.strftime('%Y-%m-%d %H:%M:%S UTC')}"
            )

        notification = NotificationSchema(
            title=title,
            message=message,
            invoice_number=invoice_number,
            products_added_count=products_added_count,
            unknown_products_count=unknown_products_count,
            duplicates_count=duplicates_count,
            timestamp=timestamp
        )

        logger.info(f"[NotificationTools] Notification generated for invoice #{invoice_number}:\n{message}")
        return notification

