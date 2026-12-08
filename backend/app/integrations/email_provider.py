from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


EMAIL_PROVIDER_VERSION = "1.0"


@dataclass(frozen=True)
class EmailMessage:

    provider: str
    mailbox_id: str
    message_id: str

    sender: str
    subject: str
    body: str

    received_at: datetime


class EmailProvider(Protocol):

    def list_messages(
        self,
        *,
        limit: int = 100,
    ) -> list[EmailMessage]:
        ...
