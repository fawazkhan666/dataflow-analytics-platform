"""Domain-level exceptions translated to HTTP responses at the API layer."""


class DomainError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


class NotFoundError(DomainError):
    pass


class ConflictError(DomainError):
    pass


class AuthenticationError(DomainError):
    pass


class ValidationError(DomainError):
    pass
