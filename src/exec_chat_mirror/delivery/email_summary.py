"""Delivery channel: send a formatted HTML email to the EA's Outlook mailbox.

Uses Mail.Send application permission via Microsoft Graph.
"""

import logging
from textwrap import dedent

from msgraph import GraphServiceClient
from msgraph.generated.models.body_type import BodyType
from msgraph.generated.models.email_address import EmailAddress
from msgraph.generated.models.item_body import ItemBody
from msgraph.generated.models.message import Message
from msgraph.generated.models.recipient import Recipient
from msgraph.generated.users.item.send_mail.send_mail_post_request_body import (
    SendMailPostRequestBody,
)

from ..chat_reader import ChatMessageSummary
from .base import DeliveryChannel

logger = logging.getLogger(__name__)

class EmailSummaryChannel(DeliveryChannel):
    """Forwards Teams chat messages to the EA as formatted HTML emails."""

    def __init__(self, client: GraphServiceClient, sender_upn: str):
        """
        Args:
            client:      App-only GraphServiceClient.
            sender_upn:  The UPN used as the 'from' address (must have Mail.Send).
                         Typically the executive's UPN so replies route correctly,
                         or a shared/service mailbox. Adjust as needed.
        """
        self._client = client
        self._sender_upn = sender_upn

    async def deliver(
        self,
        message: ChatMessageSummary,
        executive_upn: str,
        ea_upn: str,
    ) -> None:
        subject = f"[Teams Mirror] {message.sender_name or 'Unknown'} in {message.chat_name or message.chat_id}"

        body_html = self._build_html(message, executive_upn)

        msg = Message()
        msg.subject = subject
        msg.body = ItemBody()
        msg.body.content_type = BodyType.Html
        msg.body.content = body_html

        to_recipient = Recipient()
        to_recipient.email_address = EmailAddress()
        to_recipient.email_address.address = ea_upn
        msg.to_recipients = [to_recipient]

        request_body = SendMailPostRequestBody()
        request_body.message = msg
        request_body.save_to_sent_items = False

        await self._client.users.by_user_id(self._sender_upn).send_mail.post(body=request_body)
        logger.info(
            "Forwarded Teams message %s from %s → EA (%s)",
            message.message_id,
            message.sender_name,
            ea_upn,
        )

    @staticmethod
    def _build_html(message: ChatMessageSummary, executive_upn: str) -> str:
        # Escape plain-text content; HTML content is passed through as-is.
        if message.body_content_type == "html":
            content_html = message.body_content
        else:
            content_html = (
                message.body_content
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\n", "<br>")
            )

        return dedent(f"""
            <html><body style="font-family:Segoe UI,Arial,sans-serif;font-size:14px;">
            <table style="border-collapse:collapse;width:100%;max-width:680px;">
              <tr style="background:#6264a7;color:#fff;">
                <td style="padding:12px 16px;" colspan="2">
                  <strong>Microsoft Teams — Chat Mirror</strong>
                </td>
              </tr>
              <tr><td style="padding:8px 16px;color:#555;width:120px;">Executive</td>
                  <td style="padding:8px 16px;">{executive_upn}</td></tr>
              <tr style="background:#f5f5f5;">
                <td style="padding:8px 16px;color:#555;">Chat</td>
                <td style="padding:8px 16px;">{message.chat_name or message.chat_id}</td>
              </tr>
              <tr><td style="padding:8px 16px;color:#555;">From</td>
                  <td style="padding:8px 16px;">{message.sender_name or 'Unknown'}</td></tr>
              <tr style="background:#f5f5f5;">
                <td style="padding:8px 16px;color:#555;">Received</td>
                <td style="padding:8px 16px;">{message.created_datetime}</td>
              </tr>
              <tr>
                <td colspan="2" style="padding:16px;border-top:2px solid #6264a7;">
                  {content_html}
                </td>
              </tr>
              <tr style="background:#f0f0f0;">
                <td colspan="2" style="padding:8px 16px;font-size:11px;color:#888;">
                  This message was automatically forwarded by the Exec Chat Mirror service.
                </td>
              </tr>
            </table>
            </body></html>
        """).strip()