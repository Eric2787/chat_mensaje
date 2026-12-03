"""Message use cases; orchestration only, no external implementations."""
from datetime import UTC, datetime
from uuid import UUID, uuid4
from application.dtos.message_dto import CreateMessageCommand, MessageDTO, UpdateMessageCommand
from domain.entities.message import Message, MessageStatus
from domain.exceptions import (ConflictError, ForbiddenMessageOperation,
                               MessageNotFound)
from domain.repositories.message_repository import MessageRepository
from domain.services.external_ports import (AuditPort, EncryptionPort,
    GatewayPublisherPort, HistoryPort, MembershipPort)
from domain.value_objects.message_content import MessageContent

class MessageMapper:
    @staticmethod
    def to_dto(m: Message) -> MessageDTO:
        return MessageDTO(m.id, m.conversation_id, m.sender_id, m.encrypted_content,
                          m.encryption_key_id, m.status.value, m.created_at,
                          m.updated_at, m.reply_to_message_id, m.version)

class CreateMessage:
    def __init__(self, repo: MessageRepository, encryption: EncryptionPort,
                 membership: MembershipPort, publisher: GatewayPublisherPort,
                 audit: AuditPort, max_chars: int = 4000) -> None:
        self._repo, self._encryption = repo, encryption
        self._membership, self._publisher, self._audit = membership, publisher, audit
        self._max_chars = max_chars

    async def execute(self, cmd: CreateMessageCommand) -> MessageDTO:
        if not await self._membership.is_participant(cmd.sender_id, cmd.conversation_id):
            raise ForbiddenMessageOperation("Sender is not a conversation participant")
        content = MessageContent(cmd.content, self._max_chars)
        encrypted = await self._encryption.encrypt(content.value, cmd.conversation_id)
        now = datetime.now(UTC)
        message = Message(uuid4(), cmd.conversation_id, cmd.sender_id,
                          encrypted.ciphertext, encrypted.key_id,
                          MessageStatus.SENT, now,
                          reply_to_message_id=cmd.reply_to_message_id)
        await self._repo.add(message)
        payload = {"message_id": str(message.id),
                   "conversation_id": str(message.conversation_id),
                   "sender_id": str(message.sender_id), "status": message.status.value,
                   "created_at": message.created_at.isoformat()}
        await self._publisher.publish("message.created", payload)
        await self._audit.write("MESSAGE_CREATED", cmd.sender_id, message.id,
                                {"conversation_id": str(cmd.conversation_id)})
        return MessageMapper.to_dto(message)

class UpdateMessage:
    def __init__(self, repo: MessageRepository, encryption: EncryptionPort,
                 history: HistoryPort, publisher: GatewayPublisherPort,
                 audit: AuditPort, max_chars: int = 4000) -> None:
        self._repo, self._encryption, self._history = repo, encryption, history
        self._publisher, self._audit, self._max_chars = publisher, audit, max_chars

    async def execute(self, cmd: UpdateMessageCommand) -> MessageDTO:
        message = await self._repo.get_by_id(cmd.message_id)
        if not message: raise MessageNotFound(str(cmd.message_id))
        if message.sender_id != cmd.actor_id:
            raise ForbiddenMessageOperation("Only the sender can edit a message")
        if message.version != cmd.expected_version:
            raise ConflictError("Stale message version")
        content = MessageContent(cmd.content, self._max_chars)
        await self._history.record_version(message.id, message.encrypted_content,
                                           message.version)
        encrypted = await self._encryption.encrypt(content.value, message.conversation_id)
        old_version = message.version
        message.mark_edited(encrypted.ciphertext, encrypted.key_id, datetime.now(UTC))
        await self._repo.update(message, old_version)
        await self._publisher.publish("message.updated", {"message_id": str(message.id),
                                      "version": message.version})
        await self._audit.write("MESSAGE_UPDATED", cmd.actor_id, message.id,
                                {"version": message.version})
        return MessageMapper.to_dto(message)

class DeleteMessage:
    def __init__(self, repo: MessageRepository, history: HistoryPort,
                 publisher: GatewayPublisherPort, audit: AuditPort) -> None:
        self._repo, self._history = repo, history
        self._publisher, self._audit = publisher, audit

    async def execute(self, message_id: UUID, actor_id: UUID,
                      expected_version: int) -> None:
        message = await self._repo.get_by_id(message_id)
        if not message: raise MessageNotFound(str(message_id))
        if message.sender_id != actor_id:
            raise ForbiddenMessageOperation("Only the sender can delete a message")
        if message.version != expected_version: raise ConflictError("Stale message version")
        await self._history.record_version(message.id, message.encrypted_content,
                                           message.version)
        old_version = message.version
        message.soft_delete(datetime.now(UTC))
        await self._repo.update(message, old_version)
        await self._publisher.publish("message.deleted", {"message_id": str(message.id)})
        await self._audit.write("MESSAGE_DELETED", actor_id, message.id, {})
