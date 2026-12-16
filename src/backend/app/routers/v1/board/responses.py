from app.common.community_errors import BoardErrorCode
from app.http.openapi import error_responses

READ_ERRORS = error_responses(BoardErrorCode.NOT_FOUND, BoardErrorCode.UNAVAILABLE)
