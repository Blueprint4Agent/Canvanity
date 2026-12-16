from ..domain.board_permission import BoardPermissionPolicy, BoardPermissions
from ..domain.canvas_access import CanvasAccess, CanvasAccessPolicy


def provide_board_permissions() -> BoardPermissionPolicy:
    return BoardPermissions()


def provide_canvas_access() -> CanvasAccessPolicy:
    return CanvasAccess(provide_board_permissions())
