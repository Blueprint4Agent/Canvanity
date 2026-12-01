# 커뮤니티 백엔드 서비스 경계

관련 작업: [리팩토링 #71](https://github.com/Blueprint4Agent/Canvanity/issues/71). 서비스는 같은 FastAPI 애플리케이션 안의 업무 단위다. 분리 기준은 권한·변경 수명주기·조회 목적이며 파일이나 API마다 별도 클래스를 만들지 않는다.

## 업무 단위

| 소유자 | 책임 |
| --- | --- |
| `CanvasService` | 초안·메타데이터·본문·게시/취소·휴지통/복구와 좋아요 조회/등록/취소 |
| `CanvasAccessService` | 현재 계정/Board/회원·작성자/게시본 접근과 트랜잭션 안의 권한 결과 |
| `BoardPermissionService` | 역할·등급·Board 기본 정책·Shelf override의 순수 권한 평가 |
| `CanvasCommentService` | 댓글 작성자·운영자·숨김/삭제·독립 revision 정책 |
| `CanvasFeedService` / `CanvasListService` | 현재 권한의 게시본 목록 / 본인 초안·휴지통 목록 |
| `CanvasStatsService` | UTC 기간·조회 기록·활동 점수와 보존 정리 |
| Board·회원/등급·Shelf·레이아웃·구독 서비스 | 각 업무의 운영 정책과 변경 흐름 |
| `AssetService` / `BoardMediaService` | 소속별 업로드·현재 접근·파일 I/O·보상 |
| `AssetCleanupService` | 워커의 삭제 claim·재시도·완료 처리 |

Tag/Interest는 각각 독립 사전의 서비스 진입점을 유지한다. 좋아요는 `CanvasService.get_like/set_like`로 통합하며 별도 `CanvasLikeService`는 두지 않는다. 구독은 가입 권한을 부여하지 않는 별도 관계로 유지한다.

## 현재 권한 결과

게시본 접근은 Board → 활성 User → Canvas 순서의 기존 잠금과 현재 정책으로 검사한다. `CanvasAccessService.read_context`는 `CanvasReadContext`로 Board·회원·Canvas·게시본과 액션별 `actions`를 반환한다. 초안 작성자 경로에는 게시본 액션을 계산하지 않는다.

좋아요/댓글은 읽기 검사에서 조회한 등급·Board 정책·Shelf 정책의 결과를 같은 트랜잭션 안에서 재사용한다. 등급과 정책을 다시 SELECT하지 않으며 요청 사이 캐시나 과거 권한 스냅샷은 만들지 않는다. 게시본 조회와 변경은 매 요청 현재 상태를 다시 검사한다. 댓글의 작성자/운영자·상태·CAS 판단은 댓글 서비스에 남긴다.

SQL·세션·트랜잭션·ORM 쓰기·드라이버 오류 변환은 `app/models/`의 저장소/Transaction이 소유한다. 서비스는 트랜잭션이 제공하는 공개 연산을 조합하며 DB 세션을 받지 않는다.

## 공통 기술 함수

- `app/utils/cursor.py`: 기존 compact JSON/Base64URL 인코딩, 길이·허용 문자·정규 인코딩·중복 JSON key 검사. 공개 피드·본인 목록·댓글이 공유한다. domain/schema·scope·사용자·필터·시각 검증과 도메인 오류 변환은 각 서비스/모델에 남긴다.
- `app/utils/image.py`: Canvas/Board가 공유하는 이미지 디코딩·방향 보정·메타데이터 제거·WebP 변환, 공통 크기/픽셀/프레임 상수와 결과 타입. 변환 함수는 출력·누적 픽셀·프레임 상한을 검사하며 업로드 입력 크기·파일 I/O·소속별 권한·보상 흐름은 각 서비스가 담당한다.

한 서비스의 업무 파일을 공통 기술 함수 저장소로 사용하지 않는다. 순수 함수 재사용을 위해 전달 전용 서비스를 추가하지 않는다. 기존 cursor 형식·이미지 변환 결과·HTTP/오류 계약과 DB 스키마는 유지한다.

## 검증과 게시

실제 HTTP/SQLite에서 좋아요·댓글의 등급/정책 SELECT가 테이블별 1회인지 관측하고 기존 현재 권한·게시/휴지통·멱등·CAS·rollback 회귀를 유지한다. 기존 cursor 성공/거부와 이미지 변환 회귀, 격리 PostgreSQL의 경쟁/정책 재검사도 확인한다. 실제 결과와 PR 상태는 [worklog0305](../../worklog/0305-community-services-refactor.md) 및 #71을 따른다. 선행 #67 → #68 → #69 → #70 뒤의 의존 변경이며 main 병합·운영 배포와 구분한다.
