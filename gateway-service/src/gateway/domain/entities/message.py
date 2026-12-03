from dataclasses import dataclass


@dataclass
class Message:
    sender_id: str
    recipient_id: str | None
    content: str