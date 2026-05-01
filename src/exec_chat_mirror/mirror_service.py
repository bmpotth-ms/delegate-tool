"""Mirror service — orchestrates reading new chat messages and delivering them to the EA."""

import logging
from typing import AsyncIterator

from msgraph import GraphServiceClient

from .chat_reader import ChatMessageSummary, fetch_new_messages, resolve_user_id
from .config import Settings
from .delivery.base import DeliveryChannel
from .state import CursorState, JsonStateStore

logger = logging.getLogger(__name__)

class MirrorService:
    """Ties the chat reader, state store, and delivery channel together."""

    def __init__(
        self,
        client: GraphServiceClient,
        settings: Settings,
        delivery_channel: DeliveryChannel,
    ):
        self._client = client
        self._settings = settings
        self._channel = delivery_channel
        self._store = JsonStateStore(settings.state_dir)

    async def run_once(self) -> int:
        """Fetch and deliver all new messages since the last cursor. Returns count delivered."""
        exec_upn = self._settings.executive_upn
        ea_upn = self._settings.ea_upn

        logger.info("Resolving executive user id for %s …", exec_upn)
        exec_id = await resolve_user_id(self._client, exec_upn)

        cursor: CursorState = self._store.load(exec_upn)
        logger.info(
            "Fetching messages since %s …",
            cursor.last_created_datetime or "beginning",
        )

        count = 0
        last_msg: ChatMessageSummary | None = None

        async for msg in fetch_new_messages(self._client, exec_id, cursor):
            # Skip messages sent by the executive themselves (avoid self-echo).
            if msg.sender_upn and msg.sender_upn == exec_id:
                logger.debug("Skipping self-message %s", msg.message_id)
                last_msg = msg  # still advance cursor
                continue

            try:
                await self._channel.deliver(msg, exec_upn, ea_upn)
                count += 1
            except Exception:
                logger.exception("Failed to deliver message %s — will retry next cycle.", msg.message_id)
                # Stop here; we'll re-process from the last saved cursor next run.
                break

            last_msg = msg

        # Advance cursor only as far as we successfully processed.
        if last_msg:
            cursor.last_message_id = last_msg.message_id
            cursor.last_created_datetime = last_msg.created_datetime
            self._store.save(cursor)
            logger.info("Cursor advanced to %s", cursor.last_created_datetime)

        logger.info("Cycle complete — %d message(s) delivered.", count)
        return count