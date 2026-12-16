from ..domain.board_permission import BoardPermissionPolicy, BoardPermissions
from ..domain.canvas_access import CanvasAccess, CanvasAccessPolicy


def provide_board_permissions() -> BoardPermissionPolicy:
    return BoardPermissions()


class InjectedCanvasAccess(CanvasAccess, CanvasAccessPolicy):
    """도메인 정책의 생성자를 컨테이너에 노출해 등록된 보드 권한을 주입받는다."""
