# Board · Shelf · Canvas 아키텍처

2026-10-26 설계. 관련 이슈: [#3 개발 기반](https://github.com/Blueprint4Agent/Canvanity/issues/3), [#4 편집 엔진](https://github.com/Blueprint4Agent/Canvanity/issues/4), [#5 도메인 설계](https://github.com/Blueprint4Agent/Canvanity/issues/5).

| 문서                                     | 내용                                            |
| ---------------------------------------- | ----------------------------------------------- |
| [도메인과 데이터](domain-model.md)       | ERD·필드·제약·트랜잭션·게시 상태·마이그레이션   |
| [멤버십과 권한](membership-policy.md)    | 역할·등급·상태·Shelf 정책·허용/거부 행렬        |
| [API 명세](api-design.md)                | 요청/응답·권한·동시성·목록·오류·화면 경로       |
| [Board API 구현 범위](board-api-status.md) | 현재 기본 운영 API와 미디어/레이아웃/공개 목록의 남은 범위 |
| [등급 설정 API](grade-management.md)     | 이름·순서·기본값·삭제 대체·감사·예외 기본 메시지 |
| [기존 계정 수동 초대](member-invitations.md) | invite Board의 등록·기본 등급·제재 보호·감사 |
| [Board 기본 설정](board-settings.md) | 소개·규칙·관심사·공개/가입 정책·보관/복원 |
| [소유권·종료](board-lifecycle.md) | Owner 위임·보관 Board 삭제·계정/파일 경계 |
| [Shelf 관리·정책](shelf-management.md) | 분류 CRUD/정렬·직접 조회·기본/재정의 등급 정책·현재 구현 경계 |
| [Canvas 초안 기반](canvas-drafts.md) | 작성자 전용 메타데이터·JSONB 초기 문서·Shelf 이동·휴지통/복구·삭제 경계 |
| [Canvas 객체 스키마](canvas-content-schema.md) | Text/Image/Drawing/Shape/Edge·고정 버전 필드·참조/순서·문서 검증 |
| [Canvas 본문 저장](canvas-document-save.md) | PUT·문서 revision CAS·현재 권한·같은 트랜잭션의 이미지 참조·정리 경쟁 |
| [Canvas 게시·공개본](canvas-publication.md) | 초안/공개본 분리·게시 상태 CAS·현재 권한의 단건 metadata/document/이미지 열람 |
| [Board 대표 이미지·커버](board-media.md) | 현재 Owner/Admin 업로드·Board CAS·ready 슬롯 FK·guarded bytes·공유 cleanup |
| [공식 홈 레이아웃](board-home-layout.md) | 운영 GET/PUT·독립 revision/감사·방문자 projection·일관된 공개 위젯 |
| [내 Canvas 목록·휴지통](canvas-list.md) | 세션 본인 metadata/현재 Tags·최근 수정순·엄격 커서·복구 기한 |
| [공개 Canvas 목록](canvas-feed.md) | Plaza·Board·Shelf·현재 권한·최신순 커서·공식 Interest/게시Tag 필터 |
| [Canvas 자유 태그](canvas-tags.md) | 공개 Tag 검색·세션 생성·정규화 재사용·metadata 연결과 원자성 |
| [Canvas 이미지 에셋](canvas-assets.md) | 이미지 API·참조 보호·업로드 예약·Board 삭제 outbox·운영 재처리 |
| [개발과 검증](development-validation.md) | 현행 환경 감사·독립 fixture·실행·정리·검증 결과 |
| [편집 엔진 검토](editor-decision.md)     | 후보·선정 근거·문서 어댑터·브라우저 실험과 한계 |

## 결정과 적용 범위

Board는 커뮤니티, Shelf는 Board 내부의 운영 분류, Canvas는 게시글 메타데이터와 편집 문서다. MVP 게시글에는 Board와 기본 Manual Shelf가 반드시 있다. Profile 대표 홈과 My Canvas는 독립 게시글이 아니다. Plaza는 여러 Board/공개 게시글을 발견하는 조회 표면이다.

Board 홈의 UI Canvas는 `widgets`, 게시글 Content Canvas는 `nodes/edges`로 저장한다. 카메라·미니맵·렌더링 기술을 공유할 수 있으나 저장 문서·권한·API는 분리한다. UI Canvas의 공식 배치는 운영자가 편집하며 일반 방문자의 팬/줌은 임시 상태다.

회원에게는 운영 역할과 활동 등급을 별도로 부여한다. 뉴커머 등급이라고 운영 역할이 생기지 않고, Moderator라고 타인의 비공개 초안을 읽지 않는다. 회원 등급·수동 승급·등급별 읽기/글쓰기/댓글 정책은 기본 구현 범위다.

이 디렉터리의 전체 명세는 **단계별 구현의 기준**이다. 개설·조회·빈 보드 삭제 API와 화면은 [사용자 Board 개설 흐름](board-creation.md), 회원 운영과 등급 설정 API는 각 구현 계약을 따른다. 구현·검증·main 병합·배포는 이슈/PR 상태로 구분한다. 미구현 콘텐츠 경로를 배포 OpenAPI에 선행 노출하지 않는다. 실제 구현과 같은 변경에서 양쪽 OpenAPI와 생성 타입을 갱신한다. 검증용 DDL/편집기는 제품 마이그레이션·편집기로 사용하지 않는다.

## 구현 순서와 완료 경계

1. 이 문서의 도메인/정책/API 설계와 검증 기반을 확정한다. 엔진의 미검증 입력은 별도 채택 조건으로 남긴다.
2. #22/#23: Board·기본 등급/정책·Owner·Shelf·기본 홈을 한 트랜잭션으로 생성한다. 서버 권한 평가기를 먼저 적용한다.
3. #8의 최소 메타데이터/빈 문서 생성과 #24 자유 Tag를 연결한다.
4. #6/#7: 에셋·문서 저장·충돌/복구를 연결한다.
5. #8의 게시/게시 취소/공개 조회/Plaza까지 실제 수직 흐름을 검증한다.
6. #25/#26: 공식 홈 편집·댓글/좋아요/구독/통계를 구현한다.

Smart Shelf·활동량 자동 승급·가입 승인/초대·다중 Shelf·독립 개인 문서·여러 Board 공유·개인 배치·공동 편집·큰 공용 공간은 후속이다. 자동 승급을 도입해도 아래 등급/권한 모델은 유지한다.

기본 등급은 **Newcomer(뉴커머) → Pinner(피너) → Curator(큐레이터)**이며 rank는 0/10/20이다. Board 운영자는 이름·순서와 Shelf 이용 정책을 변경할 수 있고, 등급 이름을 바꿔도 grade_id 참조는 유지한다.


## 구현 진행 추적

[#71 서비스 경계 정리](service-boundaries.md)는 좋아요의 CanvasService 통합, 트랜잭션 안의 권한 결과 재사용과 cursor/image 기술 유틸의 소유권을 정의한다. API/DB 계약은 유지하며 검증/게시 상태는 worklog0305와 이슈/PR을 따른다.

[#66 Canvas 조회·활동 통계](canvas-activity-stats.md)는 실제 관계/계정별 일 조회의30일 집계와 bounded 만료 정리를 제공한다. 검증/게시 상태는 worklog0304와 이슈/PR을 따른다.

[#65 Board 구독](board-subscriptions.md)은 가입과 별도인 본인 구독 상태/변경과 현재 권한의 구독 Canvas 피드를 제공한다. 검증/게시 상태는 worklog0303과 이슈/PR을 따른다.

[#64 Canvas 댓글](canvas-comments.md)은 현재 게시본의 작성·조회·작성자 수정/삭제와 Board 운영진 숨김/복원을 제공한다. 좋아요 다음 독립 단위이며 검증/게시 상태는 worklog0302와 이슈/PR을 따른다.

[#63 Canvas 좋아요](canvas-likes.md)는 #26의 첫 독립 백엔드 단위다. 현재 게시본/Board/Shelf 정책으로 멱등 등록·취소와 집계를 제공하며 댓글·구독·통계는 별도 후속이다. 검증/게시 상태는 worklog0301과 이슈/PR을 따른다.

현재 진행은 [전체 로드맵 #1](https://github.com/Blueprint4Agent/Canvanity/issues/1), [Board·회원 운영 #22](https://github.com/Blueprint4Agent/Canvanity/issues/22), [Shelf #23](https://github.com/Blueprint4Agent/Canvanity/issues/23)에서 확인한다. [공개 가입·탈퇴 API #29](https://github.com/Blueprint4Agent/Canvanity/issues/29)는 PR #30으로 main에 반영했다. 로컬 구현·검증·게시·main 병합을 구분해 체크한다. 사용자 요청으로 신규 UI는 보류하고 백엔드 API·권한·계약부터 진행한다.


회원 운영 #31/PR #33, 등급 설정 #32/PR #34, 초대 #35/PR #36, 기본 설정 #37/PR #38, 소유권·종료 #39/PR #40, Shelf 관리 #23/PR #41, Canvas 초안 #8/PR #42와 이미지 API/삭제 outbox #6/PR #43은 main에 반영했다. 기본 Board 운영 API에 [대표 이미지/커버 백엔드 #59](board-media.md)를 연결한다. 실제 검증·게시·병합은 worklog0298과 이슈/PR을 따르며 공식 홈/공개 목록/Plaza의 제품 UI #25/#8은 후속이다. [공식 홈 #55](board-home-layout.md)는 운영 layout GET/PUT과 권한별 공개 위젯 백엔드를 제공하며 검증·게시·병합은 worklog0296 및 이슈/PR을 따른다. [공개 목록 #53](canvas-feed.md)의 백엔드 API와 실제 검증·게시·병합은 worklog0295 및 이슈/PR을 따른다. #51의 [게시/공개본 단건 열람](canvas-publication.md)은 UI와 분리해 제공하며 실제 검증·ready PR·main 병합은 worklog0294와 이슈/PR을 따른다. 자동 승급·가입 승인·이메일/토큰 초대도 별도 후속 범위다.

#5의 [객체 스키마](canvas-content-schema.md)는 PR #46, #7에서 분리한 [#47 본문 PUT/CAS·에셋 참조 원자 동기화](canvas-document-save.md)는 PR #48로 main에 반영했다. #24에서 분리한 [#49 자유 Tag 백엔드](canvas-tags.md)와 #8에서 분리한 [#51 게시](canvas-publication.md)는 main에 반영했다. [#53 공개 목록](canvas-feed.md)은 별도 백엔드 완료 단위이며 검증·게시·병합 근거는 해당 이슈/PR을 따른다. 자동 저장/복구 UI는 #7에 남기고 신규 UI는 계속 보류한다.

[#57 내 Canvas 목록·휴지통](canvas-list.md)은 기존 Board 소속 본인 행의 세션 전용 목록과 최근 수정순/복구 기한을 제공한다. UI는 보류하며 실제 검증·게시·병합은 worklog0297 및 이슈/PR을 따른다.
