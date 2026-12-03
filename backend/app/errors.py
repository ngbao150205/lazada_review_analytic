"""Application errors with safe public messages, independent of HTTP transport."""


class ApplicationError(Exception):
    """Only explicitly chosen, user-facing messages belong in this hierarchy."""


class InvalidInput(ApplicationError, ValueError):
    pass


class UnprocessableInput(InvalidInput):
    pass


class NotFound(ApplicationError, LookupError):
    pass


class Conflict(ApplicationError, RuntimeError):
    pass


class AuthenticationRequired(ApplicationError):
    pass


class RateLimited(ApplicationError):
    def __init__(self, message: str, *, retry_after: int):
        super().__init__(message)
        self.retry_after = retry_after


class OperationFailed(ApplicationError):
    """An unexpected workflow failure; chain the original error for logging."""


class UpstreamUnavailable(OperationFailed):
    pass
