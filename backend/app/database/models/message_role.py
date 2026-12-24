import enum


# Keep the str+Enum mixin: enum.StrEnum would change str(MessageRole.USER) to "user".
class MessageRole(str, enum.Enum):  # noqa: UP042
    USER = "user"
    ASSISTANT = "assistant"
    SYSTEM = "system"
