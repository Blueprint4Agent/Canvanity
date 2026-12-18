# 백엔드 요청과 모듈 구조

[백엔드 코드](../src/backend/app/)에서 요청을 추적할 때는 HTTP 경로로 라우터를 찾고, 라우터가 호출하는 유스케이스에서 업무 순서를 읽는다. 여러 영역이 함께 필요한 경우 유스케이스가 각 모듈의 공개 계약을 조합한다.

```mermaid
flowchart LR
    R[라우터] --> U[유스케이스]
    U --> M[모듈] --> P[저장소]
    U --> N[다른 모듈]
```

화살표는 실행 순서다. 코드의 의존 방향은 계약을 기준으로 정한다. 유스케이스는 모듈의 공개 계약을, 모듈은 정책과 저장소 계약을 생성자로 받는다. 구현체가 그 계약을 따르며 진입점에서 주입한다. **모듈끼리 직접 호출하거나 서로의 코드와 타입을 참조할 수 없다.** 형제 모듈의 공개 인터페이스를 주입하는 것도 금지한다.

## 요청을 따라가는 방법

1. [v1 라우터](../src/backend/app/routers/v1/router.py)에서 URL 접두사와 등록 파일을 찾는다. 예를 들어 `POST /api/v1/auth/signup`은 [가입 라우터](../src/backend/app/routers/v1/auth/signup.py)에 있다. FastAPI가 요청을 검증하고, `@inject`가 키워드 전용 인자로 선언한 유스케이스를 공급한다.
2. [RegisterUser](../src/backend/app/usecases/registration/register_user.py)는 먼저 로그인 사용 가능 여부를 확인한다. 비밀번호 처리 준비, 계정 생성, 비밀번호 저장, 로그인 식별자 등록, 환영 알림 기록을 한 트랜잭션으로 묶는다.
3. 닉네임은 계정 모듈에서, 비밀번호는 자격 증명 모듈에서 검증한다. 모듈 내부에서는 저장소 계약을 통해 영속성을 처리한다. SQLAlchemy와 외부 라이브러리 호출은 구현 어댑터에 둔다.
4. 커밋이 성공하고 이메일 인증이 필요한 경우에만 가입 인증 토큰을 발급하고 메일을 요청한다. HTTP 응답 모델과 공개 오류 계약은 라우터와 HTTP 계층이 담당한다.

## HTTP 응답과 커밋 이후 처리

`routers/v1`의 최상위 함수는 같은 파일에서 만든 `APIRouter`에 등록한 공개 엔드포인트로 한정한다. 요청 검증은 모델 메서드에 두고 OAuth 콜백 URL은 [공용 URL 함수](../src/backend/app/routers/common/urls.py)에서 만든다.

유스케이스는 `BaseOutput` 계약을 유지한다. JSON 라우터는 [ResponseModel](../src/backend/app/routers/common/responses.py)을 상속한 공개 모델을 반환한다. 예를 들어 보드 목록은 `BoardPageResponse.model_validate(output.value)`로 변환하고 CSRF 응답은 내부 `token`을 읽어 `csrf_token`으로 노출한다. 로그인과 세션 갱신은 [쿠키 데코레이터](../src/backend/app/http/responses/cookies.py)가 세션 정보를 읽을 수 있도록 `RefreshSession`을 반환하며 FastAPI가 공개 필드만 직렬화한다.

비밀번호 변경과 탈퇴 인증 코드 응답은 [CodeWindow](../src/backend/app/modules/auth/verification/interface.py)의 만료 시간과 재요청 대기 시간만 초 단위로 공개한다. 커밋 이후 메일 발송에 쓰는 [MailRecipient](../src/backend/app/modules/user/account/interface.py)는 사용자 ID, 이메일, 이름을 담는다. 비밀번호 재설정과 인증 메일 재전송은 수신자가 없으면 토큰 발급과 발송을 건너뛰고 동일한 HTTP 응답을 돌려준다.

## 주입과 트랜잭션

[주입 컨테이너](../src/backend/app/injection.py)는 `app/modules`의 `module.py`와 모듈별 `infrastructure/`, 공용 `app/infrastructure/*/provider.py`에서 구현을 찾는다. 구현 클래스는 해당 `Protocol`을 직접 상속한다. 공용 자원은 인자 없이 반환 타입을 선언한 `provide_*` 함수로 제공한다. 구현이 없거나 중복되거나 순환하면 조립 오류다. 모듈과 유스케이스는 생성자에 필요한 계약을 선언한다.

[BaseUseCase](../src/backend/app/common/usecase.py)의 `execute`에 `@transactional`을 적용하면 다음 순서로 실행된다.

```mermaid
flowchart LR
    B[사전 검사] --> E[업무 실행] --> C[커밋] --> A[후속 작업]
```

- `before_execute`가 결과를 반환하면 세션을 열지 않고 종료한다. 이때 `after_commit`도 생략한다.
- [TransactionExecutor](../src/backend/app/infrastructure/transaction.py)가 실행 단위마다 세션을 열고, 저장소는 `CurrentSession`으로 같은 세션을 참조한다. 데코레이터를 적용한 호출이 여러 개면 각 호출이 독립적인 트랜잭션을 연다.
- 본문이나 커밋에서 실패하면 후속 작업을 실행하지 않는다. DB 커밋 뒤 발생한 예외는 호출자에게 전달되며 저장한 데이터는 남는다.
- `OpenSession`이나 자체 트랜잭션을 사용하는 저장소는 커밋 범위가 별개다. 파일 저장·메일·Redis·결제도 관계형 트랜잭션에 참여하지 않는다. 중간 실패 시 재시도와 보상 방법을 먼저 정한다.

## 커뮤니티 코드 찾기

[라우터 등록](../src/backend/app/routers/v1/router.py)을 기준으로 HTTP 경로를 찾는다. 아래 파일명은 `app/routers/v1/`, 모듈명은 [app/modules/community/](../src/backend/app/modules/community/) 기준이다. 유스케이스는 업무별 패키지 아래 `<작업>.py`에 `Input`, `Output`과 작업 클래스 하나를 둔다. 같은 작업을 수행하는 여러 URL은 이 클래스를 공유한다.

| 업무 | 라우터 | 유스케이스 | 모듈 |
| --- | --- | --- | --- |
| 보드 개설·설정·홈·소유권 | [board/boards.py](../src/backend/app/routers/v1/board/boards.py) | [board](../src/backend/app/usecases/board/) | `board` |
| 회원·가입·등급·홈 배치·구독 | [board/](../src/backend/app/routers/v1/board/)의 `members.py`, `membership.py`, `grades.py`, `layout.py`, `subscription.py` | `board` | `board_membership`, `board_grade`, `board_layout`, `board_subscription` |
| 선반·등급별 정책 | `shelf.py` | [shelf](../src/backend/app/usecases/shelf/) | `shelf` |
| 초안·본문·게시·수정·휴지통 | [canvas/](../src/backend/app/routers/v1/canvas/)의 `drafts.py`, `documents.py`, `publication.py`, `lifecycle.py` | [canvas](../src/backend/app/usecases/canvas/) | `canvas` |
| 공개 피드·내 캔버스 | [canvas/feed.py](../src/backend/app/routers/v1/canvas/feed.py) | `canvas` | `canvas_feed`, `canvas_list` |
| 댓글·좋아요·통계 | `canvas/comments.py`, `canvas/likes.py`, `canvas/stats.py` | `canvas` | `canvas_comment`, `canvas_like`, `canvas_stats` |
| 캔버스 이미지·보드 미디어 | `asset.py`, `board_media.py` | [asset](../src/backend/app/usecases/asset/), [board_media](../src/backend/app/usecases/board_media/) | `asset`, `board_media` |
| 공식 관심사·자유 태그 | `interest.py`, `tag.py` | [interest](../src/backend/app/usecases/interest/), [tag](../src/backend/app/usecases/tag/) | `interest`, `tag` |
| 프로필 관심사·보드 소유자 탈퇴 제한 | `auth/me.py` | [my_account](../src/backend/app/usecases/my_account/) | `account`와 사용자 모듈을 유스케이스가 조합 |
| 파일 삭제·조회 기록 만료 | [워커](../src/backend/app/workers/) | [community_cleanup](../src/backend/app/usecases/community_cleanup/) | `cleanup`, `view_retention` |

### 보드 개설과 의존성 역전

1. `POST /api/v1/boards`를 처리하는 [라우터](../src/backend/app/routers/v1/board/boards.py)는 세션 사용자와 검증한 요청으로 [CreateBoard](../src/backend/app/usecases/board/create_board.py)의 입력을 만든다. 보드 개설 요청은 이 라우터가 정의한다. 여러 라우터가 쓰는 HTTP 모델과 타입은 [routers/common](../src/backend/app/routers/common/)에 둔다. 라우터와 모듈 양쪽에서 필요한 [주소와 가입 규칙](../src/backend/app/common/domain/community/board_fields.py)을 공유한다. [보드 주소 값 객체](../src/backend/app/modules/community/board/domain/slug.py)는 보드 모듈이 소유한다.
2. 유스케이스는 [BoardModule](../src/backend/app/modules/community/board/interface.py)의 `create`를 호출한다. [모듈 구현](../src/backend/app/modules/community/board/module.py)은 [BoardRepository 계약](../src/backend/app/modules/community/common/repository/board.py)을 통해 개설 한도, 주소 중복과 관심사를 확인하고 보드·소유자·등급·정책·선반·홈을 함께 저장한다. 라우터는 결과로 응답 본문과 `Location` 헤더를 만든다.
3. [저장소 구현](../src/backend/app/modules/community/common/infrastructure/board_repository.py)이 SQL과 잠금, 트랜잭션을 담당한다. 보드 개설에 선반이 필요해도 `board`가 `shelf`를 호출하지 않는다. 두 기능이 같은 저장 단위를 사용할 때는 `common/repository/<기능>.py`의 계약과 `common/infrastructure/<기능>_repository.py`의 구현을 공유한다.
4. 한 기능에서만 쓰는 저장소는 그 기능 안에 둔다. 예를 들어 [관심사 모듈](../src/backend/app/modules/community/interest/module.py)은 자체 [repository.py](../src/backend/app/modules/community/interest/repository.py)를 주입받고, [infrastructure/repository.py](../src/backend/app/modules/community/interest/infrastructure/repository.py)가 계약을 구현한다.

각 기능의 명령과 결과는 해당 `interface.py`에 둔다. 여러 기능이나 공용 저장소가 함께 사용하는 데이터는 [공용 인터페이스](../src/backend/app/modules/community/common/interface.py)에서 정의한다. HTTP와 모듈은 [오류 코드](../src/backend/app/common/community_errors.py)를 공유하고 [업무 예외](../src/backend/app/modules/community/common/exceptions.py)는 모듈에서 정의한다.

### 공유 정책과 트랜잭션

[공유 ORM 28개](../src/backend/app/modules/community/common/infrastructure/schema.py)는 인프라에 모은다. 도메인 정책은 [엔티티 계약](../src/backend/app/modules/community/common/domain/entity.py)으로 필요한 필드를 읽는다. [보드 권한](../src/backend/app/modules/community/common/domain/board_permission.py)과 [캔버스 접근](../src/backend/app/modules/community/common/domain/canvas_access.py)은 각각 `BoardPermissionPolicy`와 `CanvasAccessPolicy`를 구현한다. [인프라 어댑터](../src/backend/app/modules/community/common/infrastructure/provider.py)를 통해 컨테이너가 등록된 보드 권한 정책을 캔버스 접근 정책의 생성자에도 주입한다. `common/`은 개별 기능 모듈에 의존하지 않는다.

- [본문 저장](canvases.md#본문-저장)은 문서 버전과 이미지 참조를 같은 트랜잭션에서 갱신한다. [게시](canvases.md#게시와-열람)는 메타데이터·문서·게시 버전을 확인한 뒤 공개본에 태그와 이미지 참조를 고정한다. 초안만 변경한 경우 기존 공개본을 유지한다.
- [좋아요와 댓글](canvases.md#좋아요와-댓글)은 게시본 접근을 검사할 때 계산한 동작별 권한을 같은 트랜잭션 안에서만 재사용한다. 다음 요청에서는 현재 회원 상태, 등급, 보드 기본 정책과 선반별 정책을 다시 읽는다.
- [이미지 업로드](canvases.md#이미지와-삭제-복구)는 저장 의도를 먼저 커밋하고 DB 잠금 밖에서 파일을 저장한 뒤, 권한을 다시 확인해 사용 가능 상태로 바꾼다. 실패한 파일의 정리는 삭제 outbox와 워커가 맡는다. 워커는 [에셋 정리](../src/backend/app/usecases/community_cleanup/cleanup_assets.py)와 [조회 기록 만료](../src/backend/app/usecases/community_cleanup/prune_canvas_views.py)를 각각 호출한다.

세부 규칙은 [백엔드 개발 가이드](../src/backend/BACKEND.md), [커뮤니티 기능별 문서](community.md), [테스트 가이드](../src/backend/TEST.md)를 따른다.

## 검색과 페이지네이션

관리자 사용자 목록처럼 전체 건수를 제공하는 경로는 [공용 쿼리](../src/backend/app/http/dependencies/query.py)의 `PageQuery`, `PageSizeQuery`, `SearchQuery`를 사용한다. `page`는 1부터, `page_size`는 1~100까지이며 기본값은 20이다. 검색어가 200자를 넘으면 422로 거부한다. `DirectoryModule`이 양끝 공백을 제거한 뒤 빈 검색어를 필터에서 제외한다.

- [사용자 목록 저장소](../src/backend/app/modules/user/directory/infrastructure/repository.py)는 `icontains(search, autoescape=True)`로 퍼센트 기호와 밑줄을 문자 그대로 검색한다. 대소문자 비교는 DB와 정렬 규칙에 의존한다.
- 개수와 목록에 같은 권한·필터를 적용하고 고유 키로 동률을 해소한 뒤 `(page - 1) * page_size`와 한도를 SQL에 적용한다. 관리자 목록은 ID 내림차순이다. `PageResponse`의 `items`, `total`, `page`, `page_size`를 유지하고 전체 통계와 검색 건수를 구분한다. 범위 밖 페이지도 200과 빈 목록, 실제 건수와 요청 페이지를 반환한다.
- [캔버스 피드](canvases.md#목록과-커서)처럼 계속 증가하는 목록은 조회 조건에 묶인 커서를 사용한다. 페이지 사이의 고정 스냅샷을 보장하지 않는다. 기존 API 키 목록은 전체 반환 계약을 유지한다.
- [프런트 목록 훅](../src/frontend/notes/collections.md)은 서버 검색 시 제출한 값, 로컬 검색 시 입력값을 사용한다. 검색·필터·페이지 크기가 바뀌면 첫 페이지로 돌아간다. 응답 전에는 총건수를 추정해 페이지를 보정하지 않는다. 계정 전환 시 이전 요청을 취소하고 늦게 도착한 결과를 버린다. 검증에는 문자 검색, 권한별 건수, 빈 결과, 페이지 보정과 이전 계정 응답 차단을 포함한다.
