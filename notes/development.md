# 변경 영역별 검증

`make verify-plan`은 영향 **영역**, 앱 회귀 검증 깊이와 선택 명령을 보여줍니다.
`python3 scripts/verification.py plan --json`에서는 파일별 소유 영역도 확인합니다.
`make verify`가 이 계획을 실행하며 Git 거버넌스는 계속 필수입니다.

## 영향 영역과 검증 깊이

영역과 깊이는 별개입니다. 인증 변경은 앱 회귀 검증을 넓게 유지하지만,
그 이유만으로 무관한 스타일 편집기·discovery 도구까지 실행하지 않습니다.
백엔드와 편입된 프런트엔드의 변경 영역을 같은 저장소에서 합쳐 검증합니다.

| 변경 영역                                              | 선택하는 검증                                                                                         |
| ------------------------------------------------------ | ----------------------------------------------------------------------------------------------------- |
| 일반 Markdown 설명 문서(거버넌스 가이드 제외)          | UTF-8·공백·JSON 확인; 런타임 의존성 불필요                                                            |
| AGENTS·도메인·테스트 가이드, 저장소 스킬 Markdown, Git 훅    | 거버넌스·하네스 fixture와 텍스트 검증                                                                 |
| 키·구조·치환자·마크업이 같은 번역 문자열               | 텍스트·JSON만 검증                                                                                    |
| 번역 키·구조 변경                                      | 프론트 앱 정적·단위·UI·프로덕션 라우트 검증                                                           |
| 백엔드 앱·테스트·마이그레이션·의존성                   | 독립 도메인 린트·아키텍처·테스트·계약; 공유 보안/데이터는 전체 백엔드 유지                            |
| 프론트 앱·인증·API·공유 상태                           | 정적 정책·타입·API·포맷·단위 테스트, 깊이에 따른 UI·프로덕션 라우트                                   |
| 계약                                                   | 계약·생성 타입 검사와 실제 소비자 영향에 따른 앱·단위·라우트 회귀 |
| Docker·배포                                            | 환경/초기화 검사와 가짜 Docker 기반 오케스트레이션 테스트; 실제 배포 없음                             |
| Discovery 도구                                         | 도구 fixture·격리 정적 빌드·브라우저; IndexNow는 publication으로 별도 분리                       |
| 스타일 편집기                                          | 앱 회귀 검증·파일 접근 fixture·편집기 브라우저 테스트                                                 |
| 브랜딩                                                 | 공개 식별자 fixture·프로덕션 빌드/라우트; 사용자 지정 격리 빌드 포함                           |
| 검증 하네스                                            | 분류기·스케줄러·캐시·거버넌스 fixture                                                                 |
| 공유 빌드 입력(Makefile/Vite/의존성/CI)·소유 범위 불명 | 저장소 전체 영역                                                                                      |

기존 소비자를 위해 `none/docs/copy/behavior/ui/full` 깊이를 유지합니다.
`full` 깊이는 앱 전체 회귀 검증이고, `VERIFY_FULL=1`은 **모든 영역** 검증입니다.
루트/하위 AGENTS·지정 가이드와 `.agents/skills/**/*.md`는 거버넌스이며 일반 Markdown은 텍스트 검사입니다.
스킬의 실행 코드·설정 파일은 영향 영역을 명시적으로 등록하기 전까지 불명 경로의 전체 검증을 유지합니다.
비교 이력을 확인할 수 없으면 모든 영역으로 확대합니다. 손상/삭제된 번역은 앱 검증을
확대하고 잘못된 JSON은 경량 검사에서도 실패합니다. 공유 CSS는 앱 전체 검증을 유지하며,
공유 app.css 변경은 토큰/스타일을 사용하는 편집기와 discovery도 선택합니다.
도메인 전용 CSS는 아래 실제 소비자·기존 커버리지 규칙에 따라 관련 검사를 선택합니다. Discovery/home.project 번역 구조와
편집기 API/번역 구조 변경도 실제 소비 도구를 함께 선택합니다. 앱 내부의 영향을
확정할 수 없으면 앱 검사를 넓힙니다. 수동 생략·강등 플래그는 제공하지 않습니다.

기존 billing/admin 관련 검사 선택은 유지합니다. 페이지 매핑은 아래 #94 절을 따르며 백엔드 도메인 선택은 아래 #152 절을 따르며 파일명만으로 줄이지 않습니다.
인증·권한·데이터 테스트는 전체 유지합니다. 번역 키 추가가 브라우저 검사 생략을 뜻하지 않습니다.

## 실행 명령과 호환성

```sh
make verify-plan
make verify
VERIFY_BASE=$(git merge-base origin/main HEAD) make verify
VERIFY_FULL=1 make verify
VERIFY_FULL=1 VERIFY_JOBS=1 make verify # 같은 검사, 명령 묶음은 순차 실행
python3 scripts/verification.py plan --json
```

기본 비교는 HEAD 대비 staged·unstaged·untracked 전체입니다. 고정 끝점은 VERIFY_HEAD를
사용합니다. 수동 Actions/CI는 전체 영역을 검증하고 캐시를 사용하지 않습니다.
`--domain backend|frontend`는 기존 수동 CI 작업 분리를 유지합니다. 루트 거버넌스는
앱 도메인 필터와 별개로 검사합니다.

`check-app`은 무관한 하네스 fixture 없이 앱 정적 정책·타입·포맷·생성 API 차이를 검사합니다.
`verification-harness-test`는 격리 Python fixture, `app-tooling-test`는 정적 검사기 fixture를
실행합니다. `test-production`은 빌드와 프로덕션 라우트를 검사합니다. 기존 `check`,
`hooks-test`, `test-routes` 등 독립 Make 명령은 유지하며 `test-routes`는 discovery도 포함합니다.

## 제한된 병렬 실행

기본 `VERIFY_JOBS=2`에서 독립 백엔드 검사는 순서를 지키는 프론트 검사 흐름과 겹쳐
실행할 수 있습니다. `VERIFY_JOBS=1` 또는 `--jobs 1`은 비교·저사양 환경용 순차 실행입니다.
이는 명령 묶음 수이며 개별 테스트 worker 수가 아닙니다. 백엔드 pytest는 순차 실행을 유지합니다.
xdist 의존성이나 입증되지 않은 DB/프로세스 격리 변경은 추가하지 않았습니다.

프론트 생성·검사·빌드·브라우저·사용자 지정 브랜딩 빌드는 순서를 유지합니다.
별도 브라우저 명령들은 리포트 경로와 고정 포트를 공유하므로 동시에 실행하지 않습니다.
패키징은 백엔드 정적 파일 테스트를 포함한 앞선 검사가 모두 끝난 뒤 backend dist를 교체합니다.
앱 Playwright는 기존 worker 한도를 유지하면서 독립 브라우저 context를 사용하는 테스트를
`fullyParallel`로 분배합니다. CLI `--workers`는 계속 사용할 수 있습니다.
프로덕션·편집기·discovery 내부 스케줄링은 기존 설정을 유지합니다.

실패 후 새 명령을 시작하지 않고 실행 중 명령을 회수한 뒤 실패로 종료합니다.
실패 뒤 후속 패키징은 실행하지 않습니다. 실행별 `.git/verification-logs/run-*`에
개별 로그를 저장하며 명령 시간·전체 실측 시간·실패 발췌와 원문 경로를 출력합니다.
같은 checkout에서 검증 runner 두 개를 동시에 시작하지 마세요.

테스트 단위 스케줄링은 [Playwright 공식 병렬 실행 문서](https://playwright.dev/docs/test-parallel)를
따릅니다. 앱 E2E는 테스트별 context와 요청 mock을 사용하며, suite 단위 공유 page나
테스트 사이의 순차 업무 흐름·개발자 백엔드를 사용하지 않습니다.

## 결과 재사용과 통합

로컬에서 통과한 동일 명령은 내용에 결합된 결과를 최대 24시간 재사용할 수 있습니다.
소스·설정·도구·환경·빌드 출력 변경은 무효화하며 선택 명령도 키에 포함합니다.
텍스트/Git 거버넌스는 항상 검사합니다.
강제 전체 검증과 CI는 캐시를 재사용하거나 저장하지 않습니다. 실패 명령의 기존 결과는 무효화합니다.

소스·계약·문서를 같은 작업 브랜치/PR에서 통합하며 루트와 프런트 계약을 명시적으로 동기화합니다. 계약·패키징 검사는 유지합니다.
연관 수정은 하나의 작업 PR로 묶고 선택/생략 검사와 이유를 기록합니다. 통과한 같은 검사를
check/test/ci 관행 때문에 다시 실행하지 않습니다. [로컬 훅](#로컬-git-검증)도 참고하세요.

## 백엔드 테스트 환경

루트 `backend-test`와 `deployment-check`는 pytest에 `TRACING_ENABLED=false`를 지정합니다.
개발자 OTLP exporter로부터 테스트를 격리하고 macOS 하위 프로세스 fixture의 gRPC fork 충돌을
방지하기 위한 설정입니다. 런타임 `.env`는 바꾸지 않으며 tracing 전용 테스트는 mocked exporter로
명시적으로 활성화할 수 있습니다. 백엔드 테스트 가이드도 참고하세요.

## 페이지별 검증 소유 범위 (#94)

파일 단위 매핑을 기존 billing/admin에서 home(HomePage·ProjectOverview·기존 LandingPage),
profile, support, inbox, prompt-builder로 확대했습니다. Home은 home.spec.ts가 소유하고,
런타임·인증·공통 shell 검사는 runtime-modes.spec.ts에 유지합니다. Profile은 계정/사진 브라우저와
관련 컴포넌트/훅 검사를, prompt-builder는 컴포넌트와 순수 로직 검사를 유지합니다.
Support/inbox에는 전용 Vitest 파일이 없으므로 기존 브라우저 파일 전체를 선택하며 무관한 단위
검사를 만들지 않습니다. 복수 영역은 중복 없는 합집합으로 선택합니다. 공유 컴포넌트·인증/복구·
API transport·공유 CSS·앱 전체 InboxProvider와 미등록 영향, 누락된 커버리지는 넓게 검사합니다.
새 페이지는 JSX마다 제목을 등록하지 않고 테스트 파일에 연결합니다. 선택 경로는 계획과 명령별
캐시 키에 포함합니다. 프로덕션 라우트 검사 결과도 dist 내용에 결합해 누락/변경된 빌드를 재사용하지 않습니다.

Support 변경 업무는 역할별 1회, inbox 변경/오류/재시도/reload는 1회 검증하고 폭·테마 조합은
준비된 populated/closed/empty 상태에서 확인합니다. Billing 결제 변경·정보 수정·오류 복구는
대표 업무 케이스가 소유하고 반응형/테마 geometry 조합은 유지합니다. Home의 업무 탐색은
대표 1회로 줄이고 shell/footer 조합은 보존합니다. Provider/보안 분기와 실제 geometry/색상
assertion은 유지합니다. 마케팅 카드 개수와 내부 danger/text CSS 클래스 이름은 제품 계약으로
고정하지 않습니다. 기존 loginEnabled 호환성은 하나의 매개변수화된 assertion으로 유지하고,
재시도 버튼은 클릭 전후 모두 창 드래그를 시작하지 않는지 확인합니다.

성공 스크린샷은 픽셀 비교가 아닌 검토 자료입니다. 실패 캡처는 Playwright가 자동 저장하며,
성공 이미지가 필요하면 `B4F_CAPTURE_VISUALS=1 make test-ui`를 사용합니다(discovery/editor도 지원).
이 플래그로 테스트를 생략하지 않으며 향후 실제 이미지 assertion은 자료 저장 helper와 별개입니다.
페이지 최초/반복/루트 통합 시간은 PR에 남기고 시간 자체를 실패 게이트로 만들지 않습니다.
백엔드 도메인 선택은 아래 #152 절을 따릅니다.

## 독립 백엔드 도메인과 제공자 API 추가 (#152)

루트 실행기는 파일명만 보지 않고 실제 정적 import 소비 관계와 기존 도메인 테스트 경로를 선택합니다.
라우터/서비스/모델 이름과 tests/api/v1/<domain>, 필요한 integration 폴더, test\_<domain>\*.py를
연결하므로 기능마다 하네스를 등록하지 않습니다. 복수 도메인은 합집합으로 선택합니다.
런타임 변경은 smoke/OpenAPI를 유지하고 테스트만 바꾸면 해당 파일을 선택합니다.
라우터에는 API/integration 커버리지가, 저장 의존성에는 해당 integration 커버리지가 필요합니다.
누락/삭제/안전하지 않은 경로·동적/star import·소유 범위 불명은 넓힙니다. 공유 인증/API-key/
사용자/admin/billing·공통 설정/인프라·ORM/모델/마이그레이션/공통 루트 fixture 변경은 전체 백엔드를 유지하고, 도메인 전용 conftest는 해당 pytest 하위 경로를 선택합니다.
개별 pytest 케이스는 순차 실행합니다.

진입점의 예외는 새 라우터 import와 상수 API prefix의 include_router를 기존 등록 직후,
mount/return 이전에 추가하는 경우만 인정합니다. 다른 startup·전송·lifecycle·기존 등록 변경은
넓게 검사합니다. 정적 선택이 새 기능의 모든 동작을 증명하지는 않으므로 해당 인증/소유권·실패·
부수효과를 검토해야 합니다. 실행 인터페이스는 기존 make backend-test PYTEST_ARGS='tests/...'를
사용하고 선택 경로를 명령과 캐시 키에 포함합니다. 강제 전체/CI는 선택 축소와 로컬 캐시를 사용하지 않습니다.

제공자 계약은 기존 operation/component/전역 필드를 그대로 두고 path/method/component만 추가한
경우를 인정합니다. 기존 스키마의 optional 필드·상속 parameter/server·security 변경이나 삭제를
자동으로 안전하다고 가정하지 않습니다. contract-check는 내보내기 최신 여부와 고정 소비자 계약을
검사합니다. Canvanity에서는 계약을 바꾸면 src/contracts/openapi.json과 src/frontend/contracts/openapi.json을
같은 커밋에서 명시적으로 동기화하고 프런트 기준 파일로 생성 타입을 확인합니다. 새 API 채택 시
호출부도 같은 작업 PR에서 검증합니다. 계약 검사기 자체 변경은 fixture·제공자 가드·소비자 타입
검사를 포함하며 기존 스키마나 실제 소비자 변경은 넓은 회귀를 유지합니다. 선택 범위는 항상
현재 make verify-plan 결과를 따릅니다. 이 저장소에는 별도 자식 PR/pin 갱신 단계가 없습니다.

Schema rejection은 DB/가입/로그인을 반복하지 않는 라우터/모델 계층이 소유하고,
정상 저장 뒤 잘못된 요청이 기존 값을 유지하는 대표 integration은 남깁니다. 종합 시나리오가
seeded 로그인/중복 이메일을 소유하며 결제 식별자 연결은 주 사용자 1명만 준비합니다.
집계 시나리오의 기존 50명은 유지합니다. 상태/입력 없는 GET에 형식적인 integration/422/seeded나
반복 주석을 강제하지 않습니다. 백엔드 테스트 가이드를 참고하세요.

이 엄격한 판별은 [OpenAPI Paths/Components 구조](https://spec.openapis.org/oas/v3.1.0.html)를
따르며 모든 의미적 하위 호환성을 증명한다고 주장하지 않습니다. 최초/반복 실측과 생략 이유는
PR에 남기고 시간 자체를 새 실패 게이트로 만들지 않습니다.

## 실제 소비자로 판별하는 CSS 소유 범위

CSS가 `app.css`에 있다는 이유만으로 공유 변경으로 취급하지 않습니다. 변경된 각 규칙은
클래스로 시작해야 하며, `src`·`scripts`·`public`에서 실제 사용 파일을 찾습니다.
테스트·생성 출력은 제외하고, 모든 소비자가 기존 커버리지가 있는 등록 도메인에 속해야
관련 검사를 선택합니다. Home·profile·support·inbox·prompt-builder도 billing/admin과
같은 규칙을 따릅니다. 클래스에 도메인 접두사를 붙이거나 선택자마다 등록할 필요는 없습니다.
여러 소유자가 있으면 검사를 합집합으로 선택합니다.

도메인 소유 클래스와 그 자손·자식·일반 상태 선택자는 해당 도메인의 정적·단위·브라우저·빌드
검사로 연결합니다. 기존에 검토된 렌더 케이스 선택도 소유자가 모두 조건을 만족하면 유지합니다.
공유 컨트롤·전역 선택자/토큰·keyframes·소비자 또는 커버리지 누락·등록 영역 밖의 스크립트/정적
문서 생성자·형제 결합자·해석하지 못하는 구문은 넓게 검증합니다. 영향이 불명확하거나 공유되는
`app.css` 변경은 편집기·discovery 검사도 유지합니다. `VERIFY_FULL=1`과 CI는 전체 영역을
검증합니다. 저장소 전체 내용을 묶는 receipt 정책은 이번 범위에서 바꾸지 않으며,
검사별 의존성 receipt는 별도 후속 #149에 남습니다.

## 고정 응답 캐시 헤더 변경

기존 라우터에서 명시적으로 import한 FastAPI/Starlette 응답 생성자의 고정 문자열
`Cache-Control` 값만 수정한 경우에는 제한된 예외를 적용합니다. 해당 값만 가린 전체 AST를
비교하므로 import·인증·서비스 호출·응답 본문·다른 헤더는 모두 같아야 합니다.
별칭은 다른 바인딩에 가려지지 않았을 때만 허용하며 동적 값·딕셔너리 unpack·출처가
불명확한 생성자는 이 경로를 사용하지 않습니다.

이렇게 전송 헤더만 바뀌었음이 확인되면, 변경하지 않은 응답 스키마가 ORM과 같은 파일에
있다는 이유만으로 새 DB 통합 테스트를 요구하지 않습니다. 기존 도메인 테스트와 공통
smoke/OpenAPI·아키텍처·린트·계약 검사는 유지합니다. 공유/보호 도메인·모델/DB/마이그레이션·
커버리지 누락·동시에 수정한 서비스의 영속 동작과 강제 전체/CI 검증은 기존 확대 규칙을 따릅니다.
모든 Pydantic/ORM 심볼을 추론하는 기능은 아니므로 그 밖의 응답 스키마 import는 여전히
보수적으로 확대될 수 있습니다. 범위를 줄이려고 형식적인 DB 테스트를 추가하지 않습니다.


브라우저 CI는 ubuntu-24.04에서 실행한다. Frontend 검사의 Python 기반 브랜딩 검사에 uv·Python 3.12·잠금 백엔드 의존성을 준비한 뒤 Node/browser 검증을 수행한다. 현재 워크플로는 수동 실행이며 이 변경은 실제 운영 배포를 수행하지 않는다.

## 로컬 Git 검증

clone 후 `make hooks-install` 또는 `make init`을 실행합니다. 이 clone에만
`core.hooksPath=.githooks`를 설정합니다. Git은 clone할 때 훅을 자동 활성화하지 않습니다.
Canvanity는 루트 저장소에만 설치합니다. 다른 hooksPath는 덮어쓰지 않습니다.

- 커밋 훅: 실제 커밋의 Conventional Commit 제목과 Changes, Affected Files, Verification 본문을 검사합니다. 통합 merge commit은 제외합니다.
- 푸시 훅: 통합 소스·미추적 파일까지 작업 트리가 깨끗하고 푸시 대상이 현재 HEAD인지 확인합니다.
  해당 원격 main을 가져와 merge-base부터 브랜치 전체 커밋을 검증하고 기존 `make verify-plan`,
  `make verify`를 실행합니다. 이력·네트워크·의존성이 없거나 검사에 실패하면 푸시를 막습니다.
- PR 생성·제목/본문 수정 후와 병합 직전에 `PR_NUMBER=123 make git-governance-pr-check`를 실행합니다.
  현재 HEAD와 실제 GitHub PR 메타데이터를 검사합니다. PR_TITLE/PR_BODY_FILE 사전 검증도 유지합니다.

문서·번역은 경량 검사, 동작·UI·보호 영역은 기존 범위별 검사를 그대로 적용합니다.
`make hooks-test`는 격리 Git 저장소에서 커밋/푸시 차단·성공과 캐시 무효화를 검증하며 전체 검사에 포함됩니다.

검사 로그는 Git 디렉터리의 `verification-logs/`, 성공 기록은 `verification-receipts/`에 저장합니다.
성공 기록은 최대 24시간 동안 명령·소스/문서 내용과 권한·로컬 설정·도구/환경·필요한 빌드 산출물이
동일할 때만 재사용합니다. 텍스트와 커밋 규칙은 매번 검사합니다. 파일 추가/삭제/수정, 설정·도구 변경, 실패한 재검사,
만료/손상 기록, 사라진 산출물은 재사용을 막습니다. 부모 위임 검사는 동일한 자식 검사 결과를
재사용할 수 있으며 계약·브랜딩·패키징 통합은 필요한 대로 실행합니다. 서버 검증 증명은 아닙니다.
`VERIFY_FULL=1 make verify`는 전체 재검사를 강제하며 수동 GitHub 실행은 로컬 기록을 쓰지 않습니다.

GitHub Actions는 Run workflow 또는 `gh workflow run`으로만 실행합니다. 거버넌스에는 PR 번호를
지정합니다. Build는 ref/PR 검증과 명시적 이미지 발행, Desktop Build는 선택 ref의 수동 빌드를
유지합니다. PR/push/예약/태그/릴리스 자동 실행은 없습니다. main의 PR·대화 해결·삭제/강제 푸시
금지는 유지하고 필수 CI 상태만 제거합니다. 필수 승인 수는 0입니다.

훅은 미설치하거나 우회할 수 있어 GitHub가 검사 통과를 보장하지 않습니다. 기여자/에이전트는 훅 설치,
커밋 본문 검증, 실제 PR 검증과 PR 병합 절차를 지키며 일반 작업에서 훅을 건너뛰지 않습니다.

결과 지문 v2는 PATH 중복과 Git 훅 도우미 경로를 정규화합니다. 실제 경로 우선순위·도구 버전/
실행 파일·환경 설정 변화는 여전히 재검증합니다. 자식과 상위 명령은 같은 셸/도구 환경에서
실행하세요. 다른 Python 설치를 사용하면 정상적인 캐시 미스로 처리됩니다. 정적 검사와 테스트 결과를 분리하고 선택 테스트 목록을 명령 지문에 포함합니다.
브랜딩을 먼저 생성하며 자식 빌드·라우트 결과를 상위에서도 공유합니다. 자세한 범위 규칙은 이 문서의 검증 절를 참고하세요.


## 명시 승인된 main 리베이스

기본 main 푸시/삭제 차단은 유지한다. 사용자가 리베이스한 main의 원격 교체를 명시 승인했을 때만 Git 디렉터리의 `approvals` 아래 JSON으로 origin, expected_main, new_head, upstream_main, backup_ref를 지정하고 `CANVANITY_MAIN_REBASE_APPROVAL`에 파일 경로를 준다. 훅은 기존/새 SHA와 현재 upstream/main 조상 관계 및 원격 chore 백업의 정확한 기존 SHA를 확인한 뒤 기존 커밋/깨끗한 트리/전체 검증을 실행한다. 자식 검증 프로세스에는 승인 환경변수를 넘기지 않는다.

실제 푸시는 `--force-with-lease=refs/heads/main:<expected_main>`로 수행한다. 승인 파일은 특정 SHA 쌍에 한정되므로 다른 HEAD나 변경된 원격에는 사용할 수 없다. 보호 규칙을 완화하거나 훅을 끄지 않는다.
