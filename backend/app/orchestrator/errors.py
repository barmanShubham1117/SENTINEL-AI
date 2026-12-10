class OrchestrationError(Exception):
    status_code = 500
    code = "orchestration_error"


class ResearchRunNotFoundError(OrchestrationError):
    status_code = 404
    code = "research_run_not_found"


class FeedItemNotFoundError(OrchestrationError):
    status_code = 404
    code = "feed_item_not_found"


class ResearchRunConflictError(OrchestrationError):
    status_code = 409
    code = "research_run_conflict"


class ResearchInputError(OrchestrationError):
    status_code = 422
    code = "invalid_research_input"
