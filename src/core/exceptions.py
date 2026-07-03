class IntakeAgentError(Exception):
    """Base exception class for all clinical intake agent application errors."""

    pass


class SessionNotFoundError(IntakeAgentError):
    """Raised when a requested consultation session ID cannot be found in the store."""

    pass


class InvalidLLMResponseError(IntakeAgentError):
    """Raised when an LLM returns a response that cannot be parsed or lacks expected structure."""

    pass


class ValidationError(IntakeAgentError):
    """Raised when clinical validation or consistency checks fail."""

    pass


class ConversationCompletedError(IntakeAgentError):
    """Raised when operations are attempted on a conversation session that has already finished."""

    pass


class ExtractionError(IntakeAgentError):
    """Raised when structured entity extraction from a patient message fails or errors out."""

    pass
