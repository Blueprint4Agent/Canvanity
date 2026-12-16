# 백엔드 요청과 모듈 구조

[백엔드 코드](../src/backend/app/)에서 요청을 추적할 때는 HTTP 경로로 라우터를 찾고, 라우터가 호출하는 유스케이스에서 업무 순서를 읽는다. 여러 영역이 함께 필요한 경우 유스케이스가 각 모듈의 공개 계약을 조합한다.

```mermaid
flowchart LR
    R[라우터] --> U[유스케이스]
    U --> M[모듈] --> P[저장소]
    U --> N[다른 모듈]
```

## 요청을 따라가는 방법

1. [v1 라우터](../src/backend/app/routers/v1/router.py)에서 URL 접두사와 등록 파일을 찾는다. 예를 들어 `POST /api/v1/auth/signup`은 [가입 라우터](../src/backend/app/routers/v1/auth/signup.py)에 있다. FastAPI가 요청을 검증하고, `@inject`가 키워드 전용 인자로 선언한 유스케이스를 공급한다.
2. [RegisterUser](../src/backend/app/usecases/registration/register_user.py)는 먼저 로그인 사용 가능 여부를 확인한다. 비밀번호 처리 준비, 계정 생성, 비밀번호 저장, 로그인 식별자 등록, 환영 알림 기록을 한 트랜잭션으로 묶는다.
3. 닉네임은 계정 모듈에서, 비밀번호는 자격 증명 모듈에서 검증한다. 모듈 내부에서는 저장소 계약을 통해 영속성을 처리한다. SQLAlchemy와 외부 라이브러리 호출은 구현 어댑터에 둔다.
4. 커밋이 성공하고 이메일 인증이 필요한 경우에만 가입 인증 토큰을 발급하고 메일을 요청한다. HTTP 응답 모델과 공개 오류 계약은 라우터와 HTTP 계층이 담당한다.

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

아래 경로는 `src/backend/app` 기준이다. `routers/v1`에서 받은 요청은 `usecases/community`를 거쳐 `modules/community`의 계약으로 전달한다. API의 접두사와 모듈의 업무 경계는 서로 다를 수 있다.

| 업무 | 라우터 파일 | 모듈 |
| --- | --- | --- |
| 보드 개설·설정·회원·등급·홈·구독 | `board.py` | `board` |
| 선반·등급별 정책 | `shelf.py` | `board` |
| 초안·본문·게시·피드·댓글·좋아요·통계 | `canvas.py` | `canvas` |
| 캔버스 이미지·보드 대표 이미지와 커버 | `asset.py`, `board_media.py` | `asset` |
| 공식 관심사·자유 태그 | `interest.py`, `tag.py` | `catalog` |
| 프로필의 관심사·보드 소유자 탈퇴 제한 | `auth/me.py` | `account`와 사용자 모듈을 계정 유스케이스가 조합 |

- 각 모듈의 `interface.py`가 공개 연산을 정의한다. 예를 들어 [보드 개설 라우터](../src/backend/app/routers/v1/board.py)는 `CreateBoardInput`을 [CreateBoard](../src/backend/app/usecases/community/board.py)에 전달한다. 유스케이스는 [BoardModule](../src/backend/app/modules/community/board/interface.py)의 `create`를 호출하고, [구현체](../src/backend/app/modules/community/board/infrastructure/board.py)는 [저장소 계약](../src/backend/app/modules/community/common/repository.py)을 통해 같은 트랜잭션에서 초기 데이터를 저장한다. 라우터는 결과의 `value`를 사용해 응답과 `Location` 헤더를 설정한다.
- 형제 모듈 사이에는 공개 인터페이스를 포함한 직접 의존을 두지 않는다. `common/`은 개별 모듈을 가져오지 않는다.
- `app/common/community/`에 공유 DTO와 값, 입력 제한, 오류를 둔다. [저장소와 트랜잭션](../src/backend/app/modules/community/common/infrastructure/)은 보드·캔버스·에셋 등 여러 테이블을 함께 잠그는 동작을 소유한다. 이 경로의 `BoardPermissions`와 `CanvasAccess`는 현재 정책과 접근 조건을 평가한다.
- [본문 저장](community/canvas-document-save.md)은 문서 버전과 이미지 참조를 같은 트랜잭션에서 갱신한다. [게시](community/canvas-publication.md)는 메타데이터·문서·게시 버전을 확인한 뒤 공개본에 태그와 이미지 참조를 고정한다. 초안만 변경한 경우 기존 공개본을 유지한다.
- [좋아요](community/canvas-likes.md)와 [댓글](community/canvas-comments.md)은 게시본 접근을 검사할 때 계산한 동작별 권한을 같은 트랜잭션 안에서만 재사용한다. 다음 요청에서는 현재 회원 상태, 등급, 보드 기본 정책과 선반별 정책을 다시 읽는다.
- [이미지 업로드](community/canvas-assets.md)는 저장 의도를 먼저 커밋하고 DB 잠금 밖에서 파일을 저장한 뒤, 권한을 다시 확인해 사용 가능 상태로 바꾼다. 실패한 파일의 정리는 삭제 outbox와 워커가 맡는다. [정리 유스케이스](../src/backend/app/usecases/community/cleanup.py)가 `cleanup` 모듈의 에셋 정리와 활동 기록 만료 작업을 각각 호출한다.

세부 규칙은 [백엔드 개발 가이드](../src/backend/BACKEND.md), [커뮤니티 기능별 문서](community/README.md), [테스트 가이드](../src/backend/TEST.md)를 따른다.
