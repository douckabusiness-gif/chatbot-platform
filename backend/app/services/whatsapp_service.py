"""WhatsApp Cloud API Integration (Meta)
Docs: https://developers.facebook.com/docs/whatsapp/cloud-api

Flow:
  WhatsApp User → Meta → Webhook → notre API → RAG/Agent → Meta → WhatsApp User
"""
import json
import httpx
from app.core.config import get_settings

settings = get_settings()


class WhatsAppChannel:
    """WhatsApp Cloud API client for sending/receiving messages."""

    def __init__(self, phone_number_id: str, access_token: str, business_id: str = ""):
        self.phone_number_id = phone_number_id
        self.access_token = access_token
        self.business_id = business_id
        self.base_url = f"https://graph.facebook.com/v19.0/{phone_number_id}"
        self.headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json",
        }

    async def send_text(self, to: str, text: str, preview_url: bool = False) -> dict:
        """Send a text message to a WhatsApp number."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers=self.headers,
                json={
                    "messaging_product": "whatsapp",
                    "recipient_type": "individual",
                    "to": to,
                    "type": "text",
                    "text": {"preview_url": preview_url, "body": text},
                },
            )
            return resp.json()

    async def send_template(self, to: str, template_name: str, language: str = "fr",
                            parameters: list | None = None) -> dict:
        """Send a WhatsApp template message."""
        body = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": to,
            "type": "template",
            "template": {
                "name": template_name,
                "language": {"code": language},
            },
        }
        if parameters:
            body["template"]["components"] = [{
                "type": "body",
                "parameters": [{"type": "text", "text": p} for p in parameters],
            }]
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers=self.headers,
                json=body,
            )
            return resp.json()

    async def send_image(self, to: str, image_url: str, caption: str = "") -> dict:
        """Send an image via WhatsApp."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers=self.headers,
                json={
                    "messaging_product": "whatsapp",
                    "to": to,
                    "type": "image",
                    "image": {"link": image_url, "caption": caption},
                },
            )
            return resp.json()

    async def send_interactive(self, to: str, body_text: str, buttons: list[dict]) -> dict:
        """Send interactive message with buttons."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers=self.headers,
                json={
                    "messaging_product": "whatsapp",
                    "to": to,
                    "type": "interactive",
                    "interactive": {
                        "type": "button",
                        "body": {"text": body_text},
                        "action": {
                            "buttons": [
                                {"type": "reply", "reply": {"id": b["id"], "title": b["title"]}}
                                for b in buttons[:3]
                            ]
                        },
                    },
                },
            )
            return resp.json()

    async def mark_read(self, message_id: str) -> dict:
        """Mark a message as read."""
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/messages",
                headers=self.headers,
                json={
                    "messaging_product": "whatsapp",
                    "status": "read",
                    "message_id": message_id,
                },
            )
            return resp.json()

    async def verify_webhook(self, mode: str, token: str, challenge: str, verify_token: str) -> tuple[int, str]:
        """Verify WhatsApp webhook subscription."""
        if mode == "subscribe" and token == verify_token:
            return 200, challenge
        return 403, "Forbidden"


# In-memory channel registry (use DB in production with WhatsAppChannel model)
_channels: dict[str, WhatsAppChannel] = {}


def register_channel(org_id: str, phone_number_id: str, access_token: str, business_id: str = ""):
    _channels[org_id] = WhatsAppChannel(phone_number_id, access_token, business_id)


def get_channel(org_id: str) -> WhatsAppChannel | None:
    return _channels.get(org_id)
