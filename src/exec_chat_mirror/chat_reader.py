"""Read new Teams chat messages for the Executive using the Graph API.

Uses GET /users/{id}/chats/getAllMessages with a datetime filter to retrieve
only messages newer than the stored cursor. Results are sorted oldest-first so
the cursor is always advanced incrementally.

Required app permissions (admin-consented):
  - Chat.Read.All
  - User.Read.All
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import AsyncIterator

from msgraph import GraphServiceClient
from msgraph.generated.users.item.chats.get_all_messages.get_all_messages_request_builder import (
    GetAllMessagesRequestBuilder,
)

from .state import CursorState

logger = logging.getLogger(__name__)


@dataclass
class ChatMessageSummary:
    """A flattened view of a Teams chat message passed to delivery channels."""
    message_id: str
    chat_id: str
    chat_name: str | None
    sender_name: str | None
    sender_upn: str | None
    created_datetime: str  # ISO-8601 UTC
    body_content: str
    body_content_type: str  # "text" or "html"


async def resolve_user_id(client: GraphServiceClient, upn: str) -> str:
    """Resolve a UPN to an immutable Azure AD object id."""
    user = await client.users.by_user_id(upn).get()
    if user is None or user.id is None:
        raise ValueError(f"Could not resolve user '{upn}' via Microsoft Graph.")
    return user.id


async def fetch_new_messages(
    client: GraphServiceClient,
    exec_user_id: str,
    cursor: CursorState,
) -> AsyncIterator[ChatMessageSummary]:
    """Yield new chat messages for the executive since the last cursor position."""

    # Build filter: messages created after our last seen datetime.
    filter_str: str | None = None
    if cursor.last_created_datetime:
        filter_str = f"lastModifiedDateTime gt {cursor.last_created_datetime}"

    query_params = GetAllMessagesRequestBuilder.GetAllMessagesRequestBuilderGetQueryParameters(
        filter=filter_str,
        top=50,
        orderby=["lastModifiedDateTime asc"],
    )
    request_config = (
        GetAllMessagesRequestBuilder.GetAllMessagesRequestBuilderGetRequestConfiguration(
            query_parameters=query_params,
        )
    )

    page = await client.users.by_user_id(exec_user_id).chats.get_all_messages.get(
        request_configuration=request_config
    )

    while page and page.value:
        for msg in page.value:
            # Skip messages that are deleted or not from a real sender.
            if msg.deleted_date_time is not None:
                continue
            if msg.from_ is None:
                continue

            sender_name: str | None = None
            sender_upn: str | None = None
            if msg.from_.user:
                sender_name = msg.from_.user.display_name
                sender_upn = msg.from_.user.id  # object id; UPN not always returned

            body_content = ""
            body_content_type = "text"
            if msg.body:
                body_content = msg.body.content or ""
                body_content_type = str(msg.body.content_type).lower() if msg.body.content_type else "text"

            created = ""
            if msg.created_date_time:
                dt: datetime = msg.created_date_time
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                created = dt.strftime("%Y-%m-%dT%H:%M:%SZ")

            chat_id = msg.chat_id or ""
            # chat.topic is not returned by getAllMessages; we use the chat_id as fallback name.
            # A future enhancement can pre-fetch chat topics.
            chat_name = chat_id

            yield ChatMessageSummary(
                message_id=msg.id or "",
                chat_id=chat_id,
                chat_name=chat_name,
                sender_name=sender_name,
                sender_upn=sender_upn,
                created_datetime=created,
                body_content=body_content,
                body_content_type=body_content_type,
            )

        # Follow OData pagination.
        if page.odata_next_link:
            logger.debug("Fetching next page of messages …")
            page = await client.users.by_user_id(exec_user_id).chats.get_all_messages.with_url(
                page.odata_next_link
            ).get()
        else:
            break