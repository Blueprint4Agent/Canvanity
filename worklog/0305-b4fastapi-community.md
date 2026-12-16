# Commit Title

refactor: 최신 B4FastAPI 기반으로 커뮤니티 API와 계정 확장을 통합한다

# Changed File Scope

백엔드 앱과 테스트, 마이그레이션 등록, 검증 도구, 계약과 프런트 타입, 한국어 문서

# Reason

기존 기능을 보존하며 중복된 기반 리팩토링을 걷어낸다.

# Design

upstream 564b85d 위에 #70까지의 이력을 재배치한다. 공통 구현은 upstream을 사용하고 커뮤니티 권한·문서·게시·에셋 및 사용자 확장을 이식한다. 0021~0034와 단일 저장소를 유지한다.

# Verification Plan

초기 계획은 VERIFY_BASE=564b85d make verify-plan 후 make verify와 API 목록·기존 권한·동시성·계약 비교였다. 실제로는 원격 main과 재배치 브랜치의 공통 조상 0767d81부터 검증해 upstream 변경까지 포함했다.

# Impact

원격 main과 기존 PR은 유지한다. 인증과 저장소 경계, 워커와 생성 타입에 영향이 있다. 재배치된 트리와 기존 main(eb9f3f3)의 일반 병합을 0767d81 기준으로 모의 검사했을 때 충돌 경로는 131개였다. 새 기반을 보존하고자 기존 main을 다시 병합하지 않았다.

# Loop Alignment

HTTP 요청 → 유스케이스 → 모듈 → 저장소와 응답을 점검한다. 커밋 후 작업과 파일 정리를 점검한다. UI 상태 및 데스크톱 복구 변경 계획은 없다.

## 반영 결과

- #70의 04a8b6d를 출발점으로 삼았다. #72와 로컬 모듈·identity 재배치는 이력에서 제외했다. #72의 게시본 접근 결과 재사용과 정책 단일 조회 테스트만 옮겼다.
- 기본 리베이스가 과거 분기점을 보존하는 것을 임시 복제에서 확인한 뒤 rebase-merges의 rebase-cousins 방식으로 초기화부터 564b85d 위에 배치했다. 기존 작성 커밋 37개를 재배치했고 이미 upstream에 포함된 과거 동기화 병합은 중복 재생하지 않았다. 이 과정에서 제외된 단일 저장소 경로, CSRF 클라이언트와 작업 기록은 #70 원본에서 복원했다. 중간 커밋별 빌드는 검증하지 않았다.
- 충돌한 기존 모델을 새 기반에 그대로 덮어쓰지 않고 최종 통합 커밋에서 커뮤니티 DTO와 저장 구현으로 분리했다. app/routers/v1에서 @inject로 주입한 app/usecases/community의 업무에 입력을 전달한다. 모듈별 interface.py와 common/repository.py의 Protocol을 사용한다. 여러 테이블을 함께 잠그는 커뮤니티 구현은 모듈의 infrastructure와 공용 저장 어댑터에 두고 기존 OpenSession 트랜잭션 경계를 유지했다. 계정 삭제·프로필 변경은 @transactional과 CurrentSession을 공유한다.
- 커뮤니티 구간의 API 수는 boards 34, canvases 22, shelves 6, interests 4, tags 2, me 2이다. InterestCreateForm과 InterestUpdateForm은 미정의 키를 거부한다. 인증 응답의 공통 타입과 CSRF 요청 헤더를 새 생성 계약에 맞췄다.
- B4FastAPI가 worklog를 폐지한 82c63e7 이후의 고정 564b85d 이력에 속하는 13개 원본 커밋은 당시의 제목·본문 규칙을 검사한다. 새 작업 기록을 검증할 때 이전 upstream의 경로·모드·내용이 정확히 일치하는 복원 기록을 구분한다. Canvanity 작성 커밋의 제목·본문·일치하는 작업 기록 검사는 유지한다.

# Verification

- 원본 upstream 54개와 재배치된 Canvanity 작성 커밋 37개 거버넌스 검사 통과. #70 작업 기록 전체 바이트 일치, 0021~0034 마이그레이션 파일 변경 없음. SQLite 0020 → 0034 → 0020 → 0034 왕복과 외래키 검사 통과.
- #70의 138개 API method/path/operationId 일치. 커뮤니티 70개 인증·파라미터·요청 본문 참조·응답 상태 코드 일치. 양쪽 JSON 의미 동일. 격리 PostgreSQL 17 통합 12건, 좋아요·댓글 정책 조회 테스트 2건 통과.
- 최초 검증에서 소비자 계약의 Prettier 불일치가 확인돼 병렬로 실행 중이던 이전 백엔드 검사를 중단했다. 별도 SQLite 테스트에서 발견한 보드 권한 대역 주입도 수정했다. Prettier와 해당 테스트 재검사 통과.
- 프런트 단위 221건, 브라우저 UI 259건, 프로덕션 라우트 18건, 스타일 스튜디오 3건 통과. 공개 사이트 검사는 커스텀 브랜드 가드에 따라 B4A 전용 브라우저 시나리오를 실행하지 않았다.
- 별도 커뮤니티 범위 SQLite 등 368건에서 가입 정책 대역을 고친 뒤 해당 1건 통과. PostgreSQL 17은 기존 11건 성공 후 태그 잠금 관측을 새 users 프로젝션에 맞추고 태그와 활동 통계를 재검증했다. 임시 컨테이너를 정리했다.
- VERIFY_BASE=0767d81 make verify-plan → make verify 전체 15개 명령 통과(629.9초). 백엔드 1,675건 통과, 12건 건너뜀, 경고 4건(Connection._cancel 미대기 3건, argon2 버전 접근 지원 중단 예정 1건). 아키텍처 635개 파일과 경계 테스트 40건, 계약, 타입, 빌드, 패키징 검사 통과. 실제 배포와 외부 유료 서비스 호출은 범위에서 제외했다.

# State Ownership

기존 인증 API 클라이언트가 현재 요청의 CSRF 증명을 관리한다. 공유 캐시나 전역 상태를 추가하지 않았다.

# Memoization

렌더링 변경이 없어 추가하지 않는다.

# Performance Evidence

게시본 좋아요·댓글 요청에서 회원 등급, 보드 정책, 선반 정책 조회가 각각 1회임을 SQL 관측으로 확인했다.

# Page Family

## Family

화면 변경 없음

## Reference

기존 보드·캔버스 화면 유지

## Shared Rules

기존 공용 컴포넌트 유지

## Exceptions

없음

## Evidence

기존 보드·캔버스 화면 소스와 사용자 제공 브랜딩을 보존하고 생성 타입 검사를 통과했다.
