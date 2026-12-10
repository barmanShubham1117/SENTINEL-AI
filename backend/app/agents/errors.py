class AgentError(Exception):
    """Base error for agent input and output validation."""


class AgentInputValidationError(AgentError):
    """Agent input did not conform to its declared Pydantic schema."""


class AgentOutputValidationError(AgentError):
    """Agent output did not conform to its declared Pydantic schema."""
