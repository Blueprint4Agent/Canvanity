from dataclasses import dataclass
from urllib.parse import urlencode

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, RedirectResponse

from app.common.exceptions import DomainError, InvalidField
from app.http.middleware import set_request_error
from app.usecases.oauth.complete_login import failure_destination


@dataclass(frozen=True)
class ErrorSpec:
    group: str
    status: int
    message: str


HTTP_ERRORS = {
    "BOARD_NOT_FOUND": ErrorSpec("Board", status.HTTP_404_NOT_FOUND, "Board not found."),
    "BOARD_FORBIDDEN": ErrorSpec(
        "Board",
        status.HTTP_403_FORBIDDEN,
        "You do not have permission to perform this board operation.",
    ),
    "BOARD_SLUG_TAKEN": ErrorSpec("Board", status.HTTP_409_CONFLICT, "Board slug already exists."),
    "BOARD_LIMIT_REACHED": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "The board creation limit has been reached."
    ),
    "BOARD_INVALID_INTEREST": ErrorSpec(
        "Board", status.HTTP_422_UNPROCESSABLE_CONTENT, "Select active official interests."
    ),
    "BOARD_INVALID_SETTINGS": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Private boards require invite membership; include it when making a board private.",
    ),
    "BOARD_INVALID_CURSOR": ErrorSpec(
        "Board", status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid board cursor. Reload the list."
    ),
    "BOARD_REVISION_CONFLICT": ErrorSpec(
        "Board",
        status.HTTP_409_CONFLICT,
        "Board revision conflict. Reload the latest board information.",
    ),
    "BOARD_INVALID_LAYOUT_SOURCE": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Use this Board and its existing Shelves only.",
    ),
    "BOARD_LAYOUT_TOO_LARGE": ErrorSpec(
        "Board", status.HTTP_413_CONTENT_TOO_LARGE, "The layout request exceeds the byte limit."
    ),
    "BOARD_LAYOUT_REVISION_CONFLICT": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "Reload the latest official layout."
    ),
    "BOARD_LAYOUT_REVISION_EXHAUSTED": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "The layout revision limit has been reached."
    ),
    "BOARD_DELETE_CONFIRMATION": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Enter the exact board slug to confirm deletion.",
    ),
    "BOARD_NOT_EMPTY": ErrorSpec(
        "Board",
        status.HTTP_409_CONFLICT,
        "Archive the board before deleting a community with other members or content.",
    ),
    "BOARD_OWNER_CANNOT_LEAVE": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "Transfer ownership or delete the board before leaving."
    ),
    "BOARD_MEMBER_NOT_FOUND": ErrorSpec(
        "Board", status.HTTP_404_NOT_FOUND, "Board member not found."
    ),
    "BOARD_INVITEE_NOT_FOUND": ErrorSpec(
        "Board", status.HTTP_404_NOT_FOUND, "Active invitee account not found."
    ),
    "BOARD_INVITATION_CONFLICT": ErrorSpec(
        "Board",
        status.HTTP_409_CONFLICT,
        "Use member management to update an existing inactive membership.",
    ),
    "BOARD_INVALID_OWNERSHIP_TARGET": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Select another active member of this board with an active account.",
    ),
    "BOARD_INVALID_GRADE": ErrorSpec(
        "Board", status.HTTP_422_UNPROCESSABLE_CONTENT, "Select a member grade from the same board."
    ),
    "BOARD_GRADE_NOT_FOUND": ErrorSpec(
        "Board", status.HTTP_404_NOT_FOUND, "Board member grade not found."
    ),
    "BOARD_GRADE_NAME_TAKEN": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "Member grade name already exists."
    ),
    "BOARD_GRADE_RANK_TAKEN": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "Member grade rank already exists."
    ),
    "BOARD_GRADE_LIMIT_REACHED": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "The member grade limit has been reached."
    ),
    "BOARD_INVALID_GRADE_ORDER": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Provide every grade in this board exactly once.",
    ),
    "BOARD_LAST_GRADE": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "The last member grade cannot be deleted."
    ),
    "BOARD_INVALID_MEMBER_CHANGE": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "The final membership status must be active to assign an operational role.",
    ),
    "BOARD_INVALID_AUDIT_WINDOW": ErrorSpec(
        "Board",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Provide timezone-aware start and end times within a maximum window of 180 days.",
    ),
    "BOARD_REVISION_EXHAUSTED": ErrorSpec(
        "Board", status.HTTP_409_CONFLICT, "The board revision limit has been reached."
    ),
    "BOARD_MEDIA_LIMIT_REACHED": ErrorSpec(
        "Board",
        status.HTTP_409_CONFLICT,
        "Drain pending media cleanup before uploading more images.",
    ),
    "BOARD_MEDIA_CONFLICT": ErrorSpec(
        "Board",
        status.HTTP_409_CONFLICT,
        "The upload is no longer pending. Upload the image again.",
    ),
    "BOARD_MEDIA_NOT_FOUND": ErrorSpec(
        "Board", status.HTTP_404_NOT_FOUND, "Current board media not found."
    ),
    "BOARD_UNAVAILABLE": ErrorSpec(
        "Board", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to complete the board operation."
    ),
    "SHELF_NOT_EMPTY": ErrorSpec(
        "Shelf",
        status.HTTP_409_CONFLICT,
        "Move all canvases, including drafts and trash, before deleting this shelf.",
    ),
    "SHELF_NOT_FOUND": ErrorSpec("Shelf", status.HTTP_404_NOT_FOUND, "Shelf not found."),
    "SHELF_SLUG_TAKEN": ErrorSpec(
        "Shelf", status.HTTP_409_CONFLICT, "Shelf slug already exists in this board."
    ),
    "SHELF_LIMIT_REACHED": ErrorSpec(
        "Shelf", status.HTTP_409_CONFLICT, "The board shelf limit has been reached."
    ),
    "SHELF_PROTECTED": ErrorSpec(
        "Shelf", status.HTTP_409_CONFLICT, "The default or last shelf cannot be deleted."
    ),
    "SHELF_INVALID_ORDER": ErrorSpec(
        "Shelf",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Provide every shelf in this board exactly once.",
    ),
    "SHELF_INVALID_POLICY": ErrorSpec(
        "Shelf",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Notice posts and comments require explicit staff-only policies.",
    ),
    "CANVAS_NOT_FOUND": ErrorSpec("Canvas", status.HTTP_404_NOT_FOUND, "Canvas not found."),
    "CANVAS_FORBIDDEN": ErrorSpec(
        "Canvas",
        status.HTTP_403_FORBIDDEN,
        "You do not have permission to perform this canvas operation.",
    ),
    "CANVAS_INVALID_SHELF": ErrorSpec(
        "Canvas", status.HTTP_422_UNPROCESSABLE_CONTENT, "Select a manual shelf in the same board."
    ),
    "CANVAS_INVALID_TAGS": ErrorSpec(
        "Canvas", status.HTTP_422_UNPROCESSABLE_CONTENT, "Select existing tags."
    ),
    "CANVAS_INVALID_CURSOR": ErrorSpec(
        "Canvas",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Invalid canvas feed cursor. Restart the list with the current scope and filters.",
    ),
    "CANVAS_REVISION_CONFLICT": ErrorSpec(
        "Canvas",
        status.HTTP_409_CONFLICT,
        "Canvas metadata revision conflict. Reload the latest canvas.",
    ),
    "CANVAS_DOCUMENT_REVISION_CONFLICT": ErrorSpec(
        "Canvas",
        status.HTTP_409_CONFLICT,
        "Canvas document revision conflict. Reload the latest document.",
    ),
    "CANVAS_COMMENT_REVISION_CONFLICT": ErrorSpec(
        "Canvas", status.HTTP_409_CONFLICT, "Comment revision conflict. Reload the latest comment."
    ),
    "CANVAS_PUBLICATION_REVISION_CONFLICT": ErrorSpec(
        "Canvas",
        status.HTTP_409_CONFLICT,
        "Canvas publication state revision conflict. Reload the latest canvas.",
    ),
    "CANVAS_DOCUMENT_INVALID": ErrorSpec(
        "Canvas",
        status.HTTP_409_CONFLICT,
        "The stored canvas document cannot be published. Save a valid document first.",
    ),
    "CANVAS_DOCUMENT_TOO_LARGE": ErrorSpec(
        "Canvas",
        status.HTTP_413_CONTENT_TOO_LARGE,
        "Canvas document request exceeds the byte limit.",
    ),
    "CANVAS_INVALID_STATE": ErrorSpec(
        "Canvas", status.HTTP_409_CONFLICT, "Restore the canvas before editing it."
    ),
    "CANVAS_RESTORE_EXPIRED": ErrorSpec(
        "Canvas", status.HTTP_409_CONFLICT, "The canvas restoration period has expired."
    ),
    "CANVAS_UNAVAILABLE": ErrorSpec(
        "Canvas", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to complete the canvas operation."
    ),
    "ASSET_LIMIT_REACHED": ErrorSpec(
        "Asset", status.HTTP_409_CONFLICT, "The canvas asset limit has been reached."
    ),
    "ASSET_NOT_FOUND": ErrorSpec("Asset", status.HTTP_404_NOT_FOUND, "Asset not found."),
    "ASSET_INVALID_IMAGE": ErrorSpec(
        "Asset",
        status.HTTP_422_UNPROCESSABLE_CONTENT,
        "Upload a supported image within the pixel and frame limits.",
    ),
    "ASSET_TOO_LARGE": ErrorSpec(
        "Asset",
        status.HTTP_413_CONTENT_TOO_LARGE,
        "Image upload or normalized output exceeds 8 MiB.",
    ),
    "ASSET_CONFLICT": ErrorSpec(
        "Asset",
        status.HTTP_409_CONFLICT,
        "The upload is no longer pending. Upload the image again.",
    ),
    "ASSET_REFERENCED": ErrorSpec(
        "Asset", status.HTTP_409_CONFLICT, "The asset is referenced by a draft or publication."
    ),
    "ASSET_INVALID_REFERENCE": ErrorSpec(
        "Asset", status.HTTP_422_UNPROCESSABLE_CONTENT, "Use ready assets belonging to this canvas."
    ),
    "ASSET_UNAVAILABLE": ErrorSpec(
        "Asset", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to complete the asset operation."
    ),
    "TAG_UNAVAILABLE": ErrorSpec(
        "Tag", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to complete the tag operation."
    ),
    "BOARD_OWNERSHIP_REQUIRED": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "Delete your empty boards before deleting your account."
    ),
    "INTEREST_ALREADY_EXISTS": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "An interest identifier or alias is already in use."
    ),
    "INTEREST_NOT_FOUND": ErrorSpec("Auth", status.HTTP_404_NOT_FOUND, "Interest not found."),
    "INTEREST_NOT_AVAILABLE": ErrorSpec(
        "Auth", status.HTTP_422_UNPROCESSABLE_CONTENT, "Select an active official interest."
    ),
    "HANDLE_ALREADY_EXISTS": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "This profile handle is already in use."
    ),
    "CSRF_INVALID": ErrorSpec("Auth", status.HTTP_403_FORBIDDEN, "Missing or invalid CSRF token."),
    "PASSWORD_CHANGE_CODE_INVALID": ErrorSpec(
        "Auth",
        status.HTTP_400_BAD_REQUEST,
        "The password change code is invalid, expired or locked.",
    ),
    "PASSWORD_CHANGE_CODE_THROTTLED": ErrorSpec(
        "Auth",
        status.HTTP_429_TOO_MANY_REQUESTS,
        "Wait before requesting another password change code.",
    ),
    "PASSWORD_CHANGE_CODE_SEND_FAILED": ErrorSpec(
        "Auth", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to queue the password change code."
    ),
    "PASSWORD_CHANGE_FAILED": ErrorSpec(
        "Auth",
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Unable to change the password. Request a new code and retry.",
    ),
    "ACCOUNT_BILLING_REVIEW_REQUIRED": ErrorSpec(
        "Auth",
        status.HTTP_409_CONFLICT,
        "Contact the operator to reconcile subscriptions before deleting this account.",
    ),
    "ACCOUNT_DELETE_CODE_INVALID": ErrorSpec(
        "Auth",
        status.HTTP_400_BAD_REQUEST,
        "The deletion code is invalid, expired or locked. Request a new code after the cooldown.",
    ),
    "ACCOUNT_DELETE_CODE_THROTTLED": ErrorSpec(
        "Auth", status.HTTP_429_TOO_MANY_REQUESTS, "Wait before requesting another deletion code."
    ),
    "ACCOUNT_DELETE_CODE_SEND_FAILED": ErrorSpec(
        "Auth",
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "Unable to queue the deletion code. Try again later.",
    ),
    "ACCOUNT_DELETE_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to delete account."
    ),
    "ACCOUNT_DELETE_CONFIRMATION_REQUIRED": ErrorSpec(
        "Auth", status.HTTP_400_BAD_REQUEST, "Enter your current email to confirm deletion."
    ),
    "LAST_ADMIN_REQUIRED": ErrorSpec(
        "Auth",
        status.HTTP_409_CONFLICT,
        "Assign another active administrator before deleting this account.",
    ),
    "ADMIN_USERS_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to load the user directory."
    ),
    "SIGNUP_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create the user account."
    ),
    "EMAIL_ALREADY_EXISTS": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "User with this email already exists."
    ),
    "INVALID_CREDENTIALS": ErrorSpec(
        "Auth", status.HTTP_401_UNAUTHORIZED, "Incorrect email or password."
    ),
    "ACCOUNT_LOCKED": ErrorSpec("Auth", status.HTTP_423_LOCKED, "Account is temporarily locked."),
    "EMAIL_NOT_VERIFIED": ErrorSpec(
        "Auth", status.HTTP_403_FORBIDDEN, "Email verification is required."
    ),
    "LOGIN_DISABLED": ErrorSpec("Auth", status.HTTP_403_FORBIDDEN, "Login is currently disabled."),
    "EMAIL_DISABLED": ErrorSpec(
        "Auth", status.HTTP_403_FORBIDDEN, "Email-based features are disabled."
    ),
    "INVALID_TOKEN": ErrorSpec("Auth", status.HTTP_401_UNAUTHORIZED, "Invalid refresh token."),
    "INSUFFICIENT_ROLE": ErrorSpec(
        "Auth", status.HTTP_403_FORBIDDEN, "User does not have enough permissions."
    ),
    "USER_NOT_FOUND": ErrorSpec("Auth", status.HTTP_404_NOT_FOUND, "User not found."),
    "PROFILE_PHOTO_INVALID": ErrorSpec(
        "Auth", status.HTTP_422_UNPROCESSABLE_CONTENT, "Invalid profile image."
    ),
    "PROFILE_PHOTO_TOO_LARGE": ErrorSpec(
        "Auth", status.HTTP_413_CONTENT_TOO_LARGE, "Profile image exceeds the upload limit."
    ),
    "PROFILE_PHOTO_UNAVAILABLE": ErrorSpec(
        "Auth", status.HTTP_503_SERVICE_UNAVAILABLE, "Profile image storage is unavailable."
    ),
    "PROFILE_PHOTO_NOT_FOUND": ErrorSpec(
        "Auth", status.HTTP_404_NOT_FOUND, "Profile image not found."
    ),
    "PROFILE_PHOTO_CONFLICT": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "Profile image changed; refresh and try again."
    ),
    "PROFILE_UPDATE_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to update profile."
    ),
    "OAUTH_PROVIDER_NOT_ENABLED": ErrorSpec(
        "Auth", status.HTTP_400_BAD_REQUEST, "The requested OAuth provider is not enabled."
    ),
    "OAUTH_PROVIDER_CONFIG_INVALID": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "OAuth provider configuration is invalid."
    ),
    "OAUTH_IDENTITY_CONFLICT": ErrorSpec(
        "Auth", status.HTTP_409_CONFLICT, "OAuth identity is already linked to another user."
    ),
    "OAUTH_SIGNUP_FAILED": ErrorSpec(
        "Auth", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create OAuth user account."
    ),
    "OAUTH_PROVIDER_REQUEST_FAILED": ErrorSpec(
        "Auth", status.HTTP_502_BAD_GATEWAY, "OAuth provider request failed."
    ),
    "API_KEY_INVALID": ErrorSpec("APIKey", status.HTTP_401_UNAUTHORIZED, "Invalid API key."),
    "API_KEY_USER_MISMATCH": ErrorSpec(
        "APIKey", status.HTTP_403_FORBIDDEN, "API key does not belong to the authenticated user."
    ),
    "API_KEY_CREATE_FAILED": ErrorSpec(
        "APIKey", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to create API key."
    ),
    "API_KEY_NAME_ALREADY_EXISTS": ErrorSpec(
        "APIKey", status.HTTP_409_CONFLICT, "API key name already exists."
    ),
    "API_KEY_NOT_FOUND": ErrorSpec("APIKey", status.HTTP_404_NOT_FOUND, "API key not found."),
    "API_KEY_UPDATE_FAILED": ErrorSpec(
        "APIKey", status.HTTP_500_INTERNAL_SERVER_ERROR, "Failed to update API key state."
    ),
    "ADMIN_DEMO_DISABLED": ErrorSpec("Admin", status.HTTP_404_NOT_FOUND, "Demo is not available."),
    "ADMIN_DEMO_FAILED": ErrorSpec(
        "Admin", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to load demo data."
    ),
    "ADMIN_STATUS_FAILED": ErrorSpec(
        "Admin", status.HTTP_503_SERVICE_UNAVAILABLE, "Unable to inspect server status."
    ),
    "BILLING_WEBHOOK_INVALID": ErrorSpec(
        "Billing", status.HTTP_400_BAD_REQUEST, "Invalid billing webhook."
    ),
    "BILLING_WEBHOOK_UNAVAILABLE": ErrorSpec(
        "Billing", status.HTTP_503_SERVICE_UNAVAILABLE, "Billing webhook is not configured."
    ),
    "BILLING_DISABLED": ErrorSpec(
        "Billing", status.HTTP_503_SERVICE_UNAVAILABLE, "Billing is not configured."
    ),
    "BILLING_UNAVAILABLE": ErrorSpec(
        "Billing", status.HTTP_502_BAD_GATEWAY, "Payment provider is temporarily unavailable."
    ),
    "BILLING_PLAN_UNAVAILABLE": ErrorSpec(
        "Billing", status.HTTP_503_SERVICE_UNAVAILABLE, "Subscription plan is not configured."
    ),
    "BILLING_CHECKOUT_CONFLICT": ErrorSpec(
        "Billing",
        status.HTTP_409_CONFLICT,
        "An existing subscription or another checkout requires attention.",
    ),
    "BILLING_CHANGE_CONFLICT": ErrorSpec(
        "Billing",
        status.HTTP_409_CONFLICT,
        "Subscription changed. Refresh before confirming again.",
    ),
    "BILLING_METHOD_REQUIRED": ErrorSpec(
        "Billing",
        status.HTTP_409_CONFLICT,
        "Choose another default payment method before removing this one.",
    ),
    "BILLING_NOT_FOUND": ErrorSpec(
        "Billing", status.HTTP_404_NOT_FOUND, "Billing resource not found."
    ),
    "BILLING_RECONCILIATION_REQUIRED": ErrorSpec(
        "Billing", status.HTTP_409_CONFLICT, "Customer setup requires operator reconciliation."
    ),
    "INBOX_NOT_FOUND": ErrorSpec("Inbox", status.HTTP_404_NOT_FOUND, "Notification not found."),
    "INQUIRY_NOT_FOUND": ErrorSpec("Inquiry", status.HTTP_404_NOT_FOUND, "Inquiry not found."),
    "INQUIRY_CLOSED": ErrorSpec("Inquiry", status.HTTP_409_CONFLICT, "This inquiry is closed."),
    "INQUIRY_THREAD_FULL": ErrorSpec(
        "Inquiry", status.HTTP_409_CONFLICT, "Start a new inquiry to continue."
    ),
}


INTERNAL_ERROR = {"error": "INTERNAL_ERROR", "message": "An unexpected error occurred."}


def _internal_error() -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=INTERNAL_ERROR,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(request: Request, exc: RequestValidationError):
        # Pydantic input and context may contain credentials or the entire request body.
        errors = []
        for error in exc.errors():
            cause = error.get("ctx", {}).get("error")
            message = cause.public_message if isinstance(cause, InvalidField) else error["msg"]
            errors.append({"type": error["type"], "loc": error["loc"], "msg": message})
        set_request_error(request.scope, "REQUEST_VALIDATION_ERROR", exc)
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": errors}
        )

    @app.exception_handler(InvalidField)
    async def invalid_field_handler(request: Request, exc: InvalidField):
        set_request_error(request.scope, exc.code, exc)
        error = {
            "type": "value_error",
            "loc": ["body", exc.field, *exc.path],
            "msg": exc.public_message,
        }
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, content={"detail": [error]}
        )

    @app.exception_handler(DomainError)
    async def domain_exception_handler(request: Request, exc: DomainError):
        spec = HTTP_ERRORS.get(exc.code)
        if spec is None:
            set_request_error(request.scope, "INTERNAL_ERROR", exc)
            return _internal_error()
        set_request_error(request.scope, exc.code, exc)
        message = exc.public_message or spec.message
        detail: dict[str, object] = {"error": exc.code, "message": message}
        if (
            getattr(request.scope.get("route"), "name", None) == "oauth_callback"
            and spec.group == "Auth"
        ):
            return RedirectResponse(f"{failure_destination()}?{urlencode(detail)}")
        if spec.group in {"Auth", "APIKey", "Board", "Canvas"} and exc.details is not None:
            detail["details"] = exc.details
        return JSONResponse(status_code=spec.status, content={"detail": detail})

    @app.exception_handler(Exception)
    async def default_exception_handler(_request: Request, _exc: Exception):
        return _internal_error()
