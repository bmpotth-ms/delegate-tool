"""Abstract base class for delivery channels."""

from abc import ABC, abstractmethod
from ..chat_reader import ChatMessageSummary


class DeliveryChannel(ABC):
    """Interface for all delivery channels (email, Teams channel, etc.)."""

    @abstractmethod
    async def deliver(self, message: ChatMessageSummary, executive_upn: str, ea_upn: str) -> None:
        """Deliver a chat message summary to the EA."""
        ...