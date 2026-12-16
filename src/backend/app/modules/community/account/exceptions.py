from app.common.exceptions import DomainError


class BoardOwnershipRequired(DomainError):
    code = "BOARD_OWNERSHIP_REQUIRED"


class InterestNotAvailable(DomainError):
    code = "INTEREST_NOT_AVAILABLE"
