from app.common.community_errors import CanvasErrorCode
from app.http.openapi import error_responses

READ_CODES = (CanvasErrorCode.NOT_FOUND, CanvasErrorCode.UNAVAILABLE)
READ_ERRORS = error_responses(*READ_CODES)
WRITE_CODES = (*READ_CODES, CanvasErrorCode.FORBIDDEN, CanvasErrorCode.CONFLICT)
