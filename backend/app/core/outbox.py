"""Post-commit outbound actions.

Services never talk to Telegram inside a transaction. They register actions on the
``UnitOfWork``; after a successful commit the actions are handed to an ``Outbox`` which, in
production, enqueues Taskiq tasks. Tests use ``RecordingOutbox``.
"""

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol

MenuKind = Literal["cabinet", "panel", "admin", "default"]


@dataclass(frozen=True, slots=True)
class SendMessage:
    chat_id: int
    text: str
    reply_markup: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class EditMessage:
    chat_id: int
    message_id: int
    text: str
    reply_markup: dict[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class SetMenuButton:
    chat_id: int
    kind: MenuKind


@dataclass(frozen=True, slots=True)
class DeliverApplicationCard:
    """Send the application card to the teacher and store ``teacher_message_id``."""

    application_id: int


@dataclass(frozen=True, slots=True)
class RefreshApplicationCard:
    """Re-render an existing teacher card from the current application state."""

    application_id: int


@dataclass(frozen=True, slots=True)
class SyncJoinLinkMessage:
    """Send or edit the single per-link summary message for the teacher."""

    link_id: int


@dataclass(frozen=True, slots=True)
class DeliverConflictCard:
    conflict_id: int


@dataclass(frozen=True, slots=True)
class DeliverPush:
    """Send Web Push for the website notifications published under ``event_key``."""

    event_key: str


@dataclass(frozen=True, slots=True)
class DeliverPaymentNotice:
    notice_id: int


@dataclass(frozen=True, slots=True)
class DeliverCommunication:
    message_id: int


@dataclass(frozen=True, slots=True)
class SyncTeacherInbox:
    pass


@dataclass(frozen=True, slots=True)
class SyncBotViews:
    """Refresh open Telegram views from committed shared data."""


@dataclass(frozen=True, slots=True)
class RetireInboxCard:
    user_id: int
    chat_id: int
    message_id: int


@dataclass(frozen=True, slots=True)
class SendContent:
    user_id: int
    chat_id: int
    text: str
    kind: str
    file_id: str


OutboundAction = (
    SendMessage
    | EditMessage
    | SetMenuButton
    | DeliverApplicationCard
    | RefreshApplicationCard
    | SyncJoinLinkMessage
    | DeliverConflictCard
    | DeliverPush
    | DeliverPaymentNotice
    | DeliverCommunication
    | SyncTeacherInbox
    | SyncBotViews
    | RetireInboxCard
    | SendContent
)


class Outbox(Protocol):
    async def publish(self, actions: list[OutboundAction]) -> None: ...


@dataclass
class RecordingOutbox:
    """Collects published actions in memory (tests and local tooling)."""

    actions: list[OutboundAction] = field(default_factory=list)

    async def publish(self, actions: list[OutboundAction]) -> None:
        self.actions.extend(actions)

    def of_type[T](self, kind: type[T]) -> list[T]:
        return [a for a in self.actions if isinstance(a, kind)]

    def clear(self) -> None:
        self.actions.clear()
