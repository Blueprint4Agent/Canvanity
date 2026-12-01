# Commit Title

refactor: 커뮤니티 서비스 경계와 공통 처리를 정리한다

# Changed File Scope

Canvas 접근/좋아요/댓글 서비스와 라우터, 공통 cursor/image 유틸 및 기존 소비자/테스트, notes/community 서비스 경계와 README/API/좋아요/댓글 문서. 전체 23개 파일의 단일 저장소 변경이다.

# Reason

2026-12-01 사용자 요청으로 리팩토링 이슈 #71을 생성했다. 선행 PR #70 head 04a8b6d9065acb9d653457a52aa58fbb993a9a97에서 refactor/71-community-services를 만들고 구현 전에 이 계획을 기록한다. 서비스 분리 경계에서 반복되는 등급/Board 정책/Shelf 정책 조회와 기술 함수의 서비스 간 import를 없애고 작은 좋아요 서비스를 CanvasService로 통합한다.

# Design

현재 트랜잭션에서 게시본 접근을 확인하며 계산한 액션별 권한을 명시적 접근 결과로 반환해 좋아요·댓글이 재사용한다. 사용자/Board 상태 검사와 잠금 순서는 유지하고 요청 밖 캐시는 추가하지 않는다. 좋아요 get/set은 CanvasService의 공개 유스케이스로 이동하고 별도 CanvasLikeService는 제거한다. 피드·본인 목록·댓글의 공통 cursor codec과 이미지 변환을 기술 유틸로 이동하되 기존 형식·오류·제한을 보존한다. 댓글/통계/공개·본인 목록/Board 구독 등 독립 서비스 경계는 유지한다. SQL/ORM/세션/트랜잭션은 모델 저장소가 소유한다. DB 스키마와 외부 API/계약 변경은 계획하지 않는다.

# Verification Plan

기존 좋아요/댓글·Feed/본인 목록 API 및 SQLite/실제 격리 PostgreSQL 회귀와 이미지 변환 검사를 실행한다. 중복 조회가 제거되는지 실제 DB statement 관측을 추가한다. 기존 cursor의 엄격 검증과 호환성을 확인한다. VERIFY_BASE=04a8b6d9065acb9d653457a52aa58fbb993a9a97 make verify-plan → make verify를 따르며 정상 훅·ready 의존 PR·실제 거버넌스를 확인한다. 양쪽 OpenAPI/생성 타입의 기존 값과 일치 여부를 검사한다.

# Impact

내부 서비스/기술 유틸 구성과 같은 요청의 조회 수를 변경한다. 기능·데이터·환경·UI·배포는 추가하지 않는다. 선행 #67 → #68 → #69 → #70 다음 의존 PR이며 이 작업이 선행 PR 병합 승인을 뜻하지 않는다.

# Loop Alignment

요청 → 인증 → CanvasService/댓글 서비스 → 현재 권한 결과 → 모델 소유 트랜잭션 → 기존 응답 루프를 유지한다. 에셋 이미지 변환은 기존 업로드 흐름에서 동일하게 호출하고 에셋/조회 정리 작업 루프는 변경하지 않는다. 프런트/실시간/데스크톱 복구 루프는 런타임 변경이 없어 해당 없음.

# Verification

- API/SQLite·이미지·Feed/본인 목록·게시/Board 미디어 대상 263개가81.11초에 통과했다. 실제 HTTP 요청의 statement를 관측해 좋아요 PUT/댓글 POST 각각 board_member_grades/board_policies/shelf_policies SELECT가 테이블별1회임을 확인했다.
- 실제 localhost PostgreSQL 고유 schema의 좋아요·댓글·통계·게시/에셋·Board 미디어5개가8.73초에 통과했다. 동시 PUT/수정·잠금 대기 뒤 현재 정책 재검사·FK/rollback·보존·schema 정리를 확인했다. 운영 DB에는 적용하지 않았다.
- 고정 기준04a8b6d의 make verify-plan은 공유/미해결 백엔드 영향으로 전체 백엔드를 유지하고 project-init-check/project-init-test/backend-architecture-check/env-contract-check/backend-check/backend-test/contract-check를 선택했다. make verify가360.2초에 통과했고 backend1414개 성공/선택PG12개 기본skip·경고36개, lint/format·아키텍처·환경·양쪽 계약의 기존 값과 실제 OpenAPI 일치를 확인했다. PG5개는 위 별도 실행으로 확인했다.
- 이미지 변환 함수의 AST는 이름을 제외하고 원본과 동일하다. 공통 cursor의 기존 형식/엄격 검증·scope/사용자/필터 결합은 기존 API/통합 회귀로 확인했다. 과거 worklog는 변경하지 않았다.
- 책임 경계를 수동 검토했다. SQL/세션/ORM 쓰기·commit/DB 오류 변환은 저장소에 남았고 현재 접근/잠금 순서·도메인 예외·라우터→공개 서비스 호출을 유지했다. 변경 서비스의 SQL/드라이버 import나 다른 객체의 비공개 메서드 호출은 없다. 공통 기술 함수 재사용을 위한 새 서비스는 추가하지 않았다.
- 프런트/UI·실시간·데스크톱·작업 큐/배포/환경·DB migration 변경은 없다. 이 변경만의 계획에서는 프런트 회귀를 선택하지 않았고 수동으로 범위를 강등하지 않았다. 정상 훅/ready PR와 실제 게시 메타데이터는 이후 #71/PR에 기록하며 main 병합과 구분한다.

# State Ownership

기존 DB/서비스의 상태 소유권을 유지한다. 계산한 접근 결과의 수명은 같은 요청/트랜잭션 안으로 제한한다. 프런트 런타임 변경 없음.

# Memoization

해당 없음: 프런트 런타임 변경이나 새 캐시를 도입하지 않는다.

# Performance Evidence

좋아요 set/댓글 요청의 공통 read_context가 계산한 actions를 재사용해 등급·Board 정책·Shelf 정책의 반복 SELECT 3개를 제거했다. 실제 HTTP/SQLite 관측에서 각 테이블1회씩 총3회임을 확인했다. 전체 요청 지연이나 처리량의 개선 비율은 측정하지 않았다.

# Page Family

## Family

해당 없음: 백엔드 내부 리팩토링.

## Reference

현재 Canvas 좋아요·댓글·Feed/본인 목록과 Canvas/Board 이미지 업로드.

## Shared Rules

공용 접근·권한 규칙과 모델 소유 SQL/트랜잭션 및 기존 API 계약을 유지한다.

## Exceptions

없음.

## Evidence

대상263개·실제PG5개와 루트 검증360.2초/백엔드1414개가 통과했다. UI 변경은 없어 화면 비교는 해당 없음. 실제 게시 상태는 #71/PR을 따른다.
