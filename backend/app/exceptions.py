"""Domain exceptions for PaisaFlow services and repositories."""


class DomainError(Exception):
    """Base domain exception translated to a sanitized HTTP error response."""

    status_code: int = 400

    def __init__(self, detail: str, *, status_code: int | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        if status_code is not None:
            self.status_code = status_code


class BadRequestError(DomainError):
    """Raised when request query parameters or business rules are invalid."""

    status_code = 400


class NotFoundError(DomainError):
    """Raised when a requested user-owned resource does not exist."""

    status_code = 404


class ConflictError(DomainError):
    """Raised on uniqueness conflicts such as duplicate active categories or budgets."""

    status_code = 409


class ValidationDomainError(DomainError):
    """Raised on domain validation or database constraint violations."""

    status_code = 422
