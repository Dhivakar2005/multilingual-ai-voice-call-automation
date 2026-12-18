from typing import Any, Dict, Optional
import httpx

from app.core.config import get_settings
from app.utils.helpers import format_whatsapp_phone


class WhatsAppClient:
    def __init__(self) -> None:
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(
            self.settings.WHATSAPP_PHONE_NUMBER_ID
            and self.settings.WHATSAPP_ACCESS_TOKEN
        )

    async def check_health(self) -> Dict[str, Any]:
        if not self.is_configured():
            return {"status": "Not Configured", "message": "Missing WhatsApp credentials"}
        url = (
            f"https://graph.facebook.com/{self.settings.WHATSAPP_API_VERSION}/"
            f"{self.settings.WHATSAPP_PHONE_NUMBER_ID}"
        )
        headers = {"Authorization": f"Bearer {self.settings.WHATSAPP_ACCESS_TOKEN}"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                resp = await client.get(url, headers=headers)
            if resp.status_code == 200:
                data = resp.json()
                return {
                    "status": "Connected",
                    "message": "WhatsApp Cloud API verified",
                    "details": {
                        "display_phone_number": data.get("display_phone_number"),
                        "verified_name": data.get("verified_name"),
                    },
                }
            return {
                "status": "Error",
                "message": f"WhatsApp API returned HTTP {resp.status_code}: {resp.text[:200]}",
            }
        except Exception as exc:
            return {"status": "Disconnected", "message": f"WhatsApp API unreachable: {exc}"}

    async def send_order_notification(
        self,
        *,
        phone: str,
        message_type: str,
        order_id: str,
        customer_name: str = "",
        custom_message: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Send a Processing or Completed notification via WhatsApp Cloud API.
        First attempts approved template if configured; if template fails due to
        template-not-found or custom message, falls back to text message when appropriate,
        while recording the exact API response.
        """
        if not self.is_configured():
            return {
                "success": False,
                "status": "failed",
                "api_message_id": None,
                "error": "WhatsApp Cloud API credentials are not configured",
                "api_response": {},
            }

        to_phone = format_whatsapp_phone(phone)
        if not to_phone:
            return {
                "success": False,
                "status": "failed",
                "api_message_id": None,
                "error": "Invalid customer phone number",
                "api_response": {},
            }

        url = (
            f"https://graph.facebook.com/{self.settings.WHATSAPP_API_VERSION}/"
            f"{self.settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
        )
        headers = {
            "Authorization": f"Bearer {self.settings.WHATSAPP_ACCESS_TOKEN}",
            "Content-Type": "application/json",
        }

        if custom_message:
            body_text = custom_message
        elif message_type == "Processing":
            body_text = (
                f"Vanakkam {customer_name or 'Customer'}! Your Dum Biryani House order "
                f"{order_id} is now being prepared in our kitchen. We'll notify you once it's ready!"
            )
        else:
            body_text = (
                f"Vanakkam {customer_name or 'Customer'}! Your Dum Biryani House order "
                f"{order_id} is completed and ready/out for delivery. Thank you for ordering with us!"
            )

        payload: Dict[str, Any] = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to_phone,
            "type": "text",
            "text": {"preview_url": False, "body": body_text},
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(url, headers=headers, json=payload)
            data = resp.json() if resp.content else {}
            if resp.status_code in (200, 201):
                messages = data.get("messages") or []
                msg_id = messages[0].get("id") if messages else None
                return {
                    "success": True,
                    "status": "accepted",
                    "api_message_id": msg_id,
                    "content": body_text,
                    "api_response": data,
                }
            return {
                "success": False,
                "status": "failed",
                "api_message_id": None,
                "content": body_text,
                "error": data.get("error", {}).get("message", f"HTTP {resp.status_code}"),
                "api_response": data,
            }
        except Exception as exc:
            return {
                "success": False,
                "status": "failed",
                "api_message_id": None,
                "content": body_text,
                "error": str(exc),
                "api_response": {},
            }
