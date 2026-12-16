# 인프라와 비동기 작업

[개발 환경](development.md)에서 API와 워커를 함께 실행할 때는 같은 DB, 저장 위치, 암호화 키를 사용합니다.
[배포 절차](deployment.md)에 따라 스키마를 최신 버전까지 적용하고 API·워커·Beat의 작업 계약을 맞춥니다.

## Celery 백그라운드 실행

Celery 5.6 워커는 API와 별도 프로세스로 실행합니다. 인증 메일에는 워커가 필요하고,
주기 작업에는 워커와 배포당 한 개의 Beat가 필요합니다. 이메일이 꺼져 있어도 파일 정리와 조회 기록 삭제에는 둘 다 필요합니다.

| Beat 작업 | 간격 | 한 번에 처리하는 범위 |
| --- | --- | --- |
| `b4fastapi.notifications.drain` | 60초 | 계정·구독 메일 outbox에서 최대 10건 발송 |
| `b4fastapi.billing.reconcile` | 300초 | 오래된 구독 상태 최대 50건을 Stripe와 동기화 |
| `canvanity.assets.cleanup` | 60초 | 보드·캔버스 이미지 삭제 대기열에서 기본 20건 처리 |
| `canvanity.canvas_stats.cleanup` | 3600초 | UTC 기준 최근 30일을 벗어난 일별 조회 기록 최대 1,000건 삭제 |

[Celery 설정](../src/backend/app/infrastructure/celery/provider.py)이 일정을 등록합니다.
구독 정합성 복구는 0012–0013 마이그레이션에 의존합니다. [결제 정책](billing.md)에 따라
서버에서 동기화하며 브라우저는 주기적으로 조회하지 않습니다.
[캔버스 통계](canvases.md)는 정리 작업이 밀려도 기간 밖의 조회를 집계에서 제외합니다.

### 로컬 실행

`make backend-install`, `make env-sync` 후 실제 Redis를 실행합니다.
`src/backend/.env`의 `CELERY_BROKER_URL`이 비어 있으면 기존 Redis 연결 설정을
사용합니다. API의 `REDIS_IN_MEMORY=true`와 관계없이 Celery는 실제 Redis가
필요합니다. TLS 연결은 `rediss://` URL을 사용하고 비밀키를 명령행에 넣지 않습니다.

각 터미널에서 실행합니다.

```sh
make celery-worker
make celery-beat
make celery-ping
make celery-probe
```

probe 출력 ID는 발행 확인입니다. worker 로그의 `Celery probe completed`와
동일한 task ID로 실행 완료를 확인합니다.
로컬 기본 풀은 macOS용 solo이고 프로세스 기반
시간 제한을 보장하지 않습니다. Linux 운영은 prefork를 사용합니다.
`CELERY_POOL=prefork CELERY_CONCURRENCY=2 make celery-worker`로 실행할 수 있습니다.
로컬 Beat 파일은 `CELERY_BEAT_SCHEDULE`로 지정하며 기본값은
`/tmp/b4fastapi-celerybeat`입니다. 여러 배포는 경로를 구분합니다.

### Docker

`make docker-build`, `make docker-env-sync` 후 `docker/.env`에 실제 broker를
설정합니다. 내장 Redis는 `cd docker && docker compose up -d redis`로 먼저
실행하고 외부 Redis를 쓰면 해당 URL을 설정합니다. 루트에서 실행합니다.

```sh
make docker-celery-up
make docker-celery-down
```

선택형 celery 프로필은 앱 이미지로 worker(prefork 2개)와 Beat를 실행하고
Beat 상태를 볼륨에 저장합니다. 이 명령은 DB/Redis를 자동으로 교체하지 않습니다.
`make docker-up`과 `make docker-deploy`는 LOGIN_ENABLED와 EMAIL_ENABLED가 모두 true이면 worker를 먼저
배포하고 상태 확인 후 API를 갱신합니다. API가 fakeredis를 쓰더라도 메일 broker가
내장 Redis이면 Redis도 먼저 시작합니다. worker 상태 확인 실패 시 API 배포는
진행하지 않습니다. worker는 SMTP 설정과 선택적 시작 연결 검증을 수행합니다.
Beat는 계속 선택 사항이며 일정 변경 시 docker-celery-up으로 갱신합니다.
API와 worker의 task 계약 호환성을 유지합니다.
컨테이너 간 Redis 주소에 localhost를 쓰지 않습니다. 시작 재시도는 있지만
Compose 시작 성공이 worker 준비 완료를 뜻하지는 않습니다. worker 컨테이너에서
`./.venv/bin/celery -A app.workers.app:celery_app inspect ping` 및
`call b4fastapi.probe`로 확인합니다. API readiness는 Celery 상태를 검사하지 않습니다.

### 실행 규칙

- JSON, UTC, 설정 가능한 전용 큐와 Redis 키 접두사를 사용합니다. Redis를
  공유하는 배포마다 CELERY_QUEUE와 CELERY_KEY_PREFIX를 다르게 지정합니다.
  접두사는 접근 권한 격리를 대신하지 않습니다.
- 완료 후 ACK, worker 유실 시 재전달, prefetch 1, soft/hard 제한 240/300초,
  visibility timeout 3600초입니다. 중복 실행이 가능하므로 작업 멱등성이 필요합니다.
  반복적으로 프로세스를 종료시키는 작업은 계속 재전달될 수 있어 감시·격리가 필요합니다.
- 일반 예외의 자동 재시도는 없습니다. 도메인별 일시 오류에 한정해 재시도를
  구성합니다. 메일 작업의 제한된 재시도와 실패 보관은 아래 규칙을 따릅니다.
- `TaskPublisher.publish`는 스레드에서 발행하고 task/trace ID를 전달합니다.
  인자 로그 표시를 숨겨도 broker에는 실제 payload가 저장됩니다. 발행 오류는
  호출자에게 전달하며 타임아웃은 결과 불명일 수 있습니다. task ID만으로
  중복 실행이 방지되지는 않습니다.
- 로그 상관관계만 연결하며 OTel span은 전달하지 않습니다. 별도 프로세스에서
  기존 API의 OTel exporter 초기화는 실행되지 않습니다.
- 결과 backend는 비활성입니다. 구독 일정·멱등키는 DB에 저장하고 Beat는
  짧은 실행 대상 조회 작업을 발행합니다. 한 달 countdown은 사용하지 않습니다.
  DB와 broker 간 유실 방지가 필요하면 outbox와 복구 절차를 추가합니다.
  Redis의 AOF·백업·eviction 정책도 내구성에 영향을 줍니다.
- Celery는 결제나 SMTP의 정확히 한 번 실행을 보장하지 않습니다.

### 인증 메일 처리

가입 인증·비밀번호 재설정·환영 인사·탈퇴 인증·비밀번호 변경 메일은 `MailModule`이 요청합니다.
[메일 워커](../src/backend/app/workers/mail.py)의
`b4fastapi.mail.send` 작업이 모듈을 통해 발송합니다. API의 BRPOP worker는 제거했습니다.
EMAIL_ENABLED=false이면 발행과 소비 모두 건너뜁니다. 기존
EMAIL_QUEUE_MAX_RETRIES=3, EMAIL_QUEUE_RETRY_DELAY_SECONDS=2를 유지하며
최초 시도 + 최대 3회 재시도입니다. countdown 대기 중 worker를 점유하지 않습니다.
EMAIL_QUEUE_BLOCK_TIMEOUT_SECONDS는 제거했으며 기존 로컬 값은 env 동기화 시
정리할 수 있습니다.

작업은 토큰 TTL에 따른 생성·만료 시각을 포함합니다. 만료되거나 잘못된 작업은
SMTP를 호출하지 않고 실패 보관합니다. 실제 토큰 검증은 API가 계속 담당합니다.
토큰 재발급·사용으로 TTL 전에 무효화된 링크까지 worker가 확인하지는 않습니다.

최종 실패는 Celery Redis의 `<CELERY_KEY_PREFIX>mail:failures` hash에 task ID를
키로 저장합니다. 원래 메시지, trace ID, 이유, 시도 횟수, 실패 시각이 포함됩니다.
같은 ID의 재저장은 덮어쓰므로 중복 기록이 쌓이지 않습니다. 로그에는 SMTP 오류
원문이나 토큰 링크를 넣지 않습니다. 실패 보관 완료도 task 완료이므로 Celery의
SUCCESS가 메일 발송 성공을 의미하지는 않습니다.

보관 실패 시 failure_reason을 포함한 새 메시지로 60초 후 보관만 재시도하며
SMTP는 다시 호출하지 않습니다. 이 보관 재시도는 Redis 복구까지 계속됩니다.
다만 새 메시지 발행 자체가 실패하거나 ACK 전에 worker가 종료되면 원래 작업이
재전달되어 SMTP가 중복 호출될 수 있습니다. 정확히 한 번 발송은 보장하지 않습니다.
worker 상태, 재시도 로그, 실패 보관 건수를 감시하고 반복 크래시는 운영자가 격리합니다.

실패 기록에는 수신자와 비밀 링크가 포함됩니다. Redis 접근을 제한하고 보관·정리
정책을 운영해야 합니다. 자동 만료나 공개 조회 API는 없으며 안전한 운영 세션에서
HLEN으로 건수, 필요할 때만 개별 기록을 확인합니다. 실패한 인증 메일은 그대로
재생하지 말고 새 링크를 요청합니다. 내구성은 Redis AOF·백업·eviction 설정에
의존합니다. SQL migration은 없습니다.

### 기존 큐에서 전환

1. 가입·인증 재발송·비밀번호 재설정 요청을 잠시 중지합니다.
2. 기존 API/worker를 유지해 queue:mail:jobs를 비우고 진행 중인 전송·재시도도
   끝났는지 확인합니다. 큐 길이 0만으로 처리 완료를 판단하지 않습니다.
3. queue:mail:dlq를 안전하게 확인·백업합니다. 기존 DLQ를 보존합니다. Redis 전체를 비우거나 기존 JSON을 Celery 큐에 복사하지 않습니다.
4. 새 이미지·설정과 worker를 먼저 배포한 뒤 API를 배포합니다. Docker는 메일이
   켜져 있으면 worker 상태를 먼저 확인합니다. 수동 배포는 ping과 테스트 메일함을
   확인한 다음 요청을 재개합니다. 기존 실패 건은 새 링크 발급으로 처리합니다.
5. 롤백할 때도 발행을 중지하고 Celery 작업을 먼저 처리합니다. 구버전 API는
   Celery 메시지를 소비하지 못합니다.

자동 가져오기는 하지 않습니다. 아직 메일을 쓰지 않았거나 대기 작업이 없으면
이전할 backlog는 없습니다. 기존 producer가 발행하는 동안 새 worker만 실행하는
전환은 지원하지 않습니다.

## 생명주기 이메일 발송·복구

구독 변경과 계정 삭제가 확정되면 0011 마이그레이션으로 만든 SQL outbox에 암호화된 발송 예약을 저장합니다.
인증 메일에서 사용하는 Redis 실패 기록과 복구 절차가 다릅니다.

### 발송 기준

| 계기 | 수신자·확정 조건 | 안내 |
| --- | --- | --- |
| 최초 `invoice.paid` | 활성 로컬 계정 이메일. 서명·모드·고객 일치, 최초 paid 청구서의 완전한 단일 항목 가격과 현재 활성 구독 가격 일치 | 구독 시작 |
| `customer.subscription.updated` | 활성 로컬 계정 이메일. 실제 가격 전환, 현재 active·결제 대기 없음, 제공자 현재 가격이 이벤트와 일치 | 적용된 요금제 변경 |
| `customer.subscription.deleted` | 활성 로컬 계정 이메일. cancellation_requested로 종료되고 새 비종료 구독 없음 | Free 전환 완료 |
| 계정 삭제 | 본인 삭제 인증을 통과한 계정 이메일. 삭제와 outbox 예약이 같은 DB 트랜잭션으로 완료 | 계정 삭제 완료 |

해지 **예약**, 복원, 결제 실패·추가 인증·갱신, 복귀 URL, 결제 대기 업그레이드,
알 수 없는 가격은 앱 생명주기 메일을 보내지 않습니다. 상태 동기화 이벤트 범위는 결제 가이드를 따릅니다.
항목이 누락·복잡·잘렸거나 최초 가격이 오래된 청구서는 안내를 생략하며 Stripe 영수증을 기준으로 봅니다.
복잡한 청구 상품을 지원하려면 별도 안내 정책이 필요합니다.

금전 영수증·갱신 알림·실패/인증 복구는 Stripe, 위 계정/플랜 안내는 앱이 담당합니다.
운영 전 Dashboard 고객 메일·결제 복구 스위치를 확인해야 하며 기본 활성화를 가정하지 않습니다.
Stripe 해지 완료 안내도 켠 경우 완료 메시지 담당을 하나로 정합니다. 앱이 API로 제공자 메일을 끄지는 않습니다.
공식 [영수증](https://docs.stripe.com/receipts),
[고객 메일](https://docs.stripe.com/billing/revenue-recovery/customer-emails)을 참고하세요.

결제 메일 언어는 현재 Stripe Customer `preferred_locales` 중 첫 지원 언어(ko/en, 지역 접미사 지원)를
사용하고 없으면 영어입니다. 예약 시 암호화한 payload에 저장합니다. 해당 고객의 제공자 언어 설정을
지정해야 하며 앱 표시 언어 변경만으로 Stripe에 저장되지는 않습니다.
삭제 완료는 인증된 삭제 요청의 Accept-Language를 사용합니다.
한국어/영어 제목·HTML·일반 텍스트·버튼/대체 링크를 제공하며 결제는 `/settings?section=billing`,
삭제는 `/home`으로 연결합니다. 삭제 인증 코드 메일은 완료 메일과 별개이며 완료 CTA가 없습니다.

### 유실·중복 처리

`OutboxModule.wake_delivery`가 Celery `b4fastapi.notifications.drain`을 빈 payload로 깨우고,
워커가 `MailDelivery`와 브랜드 템플릿을 사용해 발송합니다. Beat는 매분 조회하므로 브로커 깨우기 실패로
커밋한 예약이 유실되지 않습니다. Worker와 Beat 하나를 실행해야 하며 HTTP 요청에서 SMTP를 실행하지 않습니다.

삭제와 예약은 함께 커밋됩니다. outbox 저장이 실패하면 삭제도 롤백됩니다.
커밋 후 Redis 정리·브로커 실패는 사용자를 복원하지 않으며 예약도 남습니다.
결제는 Stripe와 DB를 같은 트랜잭션으로 묶을 수 없습니다. 서명 웹훅에서 현재 상태를 조회·동기화한 뒤,
outbox 저장까지 마친 후 성공을 응답합니다. 예약 전 실패는 비성공 응답으로 제공자 재전송을 유도합니다.
결제 변경 요청에서 이메일을 별도로 직접 발송하지 않습니다. 오래된 이벤트는 의도적으로 생략하며
Beat는 구독 상태를 복구할 뿐 과거 안내 이벤트를 재생성하지는 않습니다.

시작/종료는 구독 의미 키, 적용된 변경은 구독+이벤트 ID로 중복 제거합니다.
초 단위 타임스탬프를 키로 사용하지 않아 같은 초의 반복 전환을 합치지 않습니다.
이전 타임스탬프/가격 키도 확인해 업그레이드 후 과거 메일 재발송을 막습니다.
구·신 생산자를 동시에 운영하면 다른 키 형식 간 원자적 중복 제거는 보장할 수 없으므로 버전을 맞춰 배포합니다.
동일 의미라도 Stripe 이벤트 ID가 다르면 별도 안내가 생성될 수 있으며 이벤트·SMTP의 정확히 한 번 발송을
보장하지 않습니다. [공식 이벤트 순서 안내](https://docs.stripe.com/webhooks#event-ordering)를 참고하세요.
현재 제공자 상태를 다시 검증해 오래된 플랜 안내를 억제합니다.

### 재시도·보존·접근 범위

각 시도는 5분 임대를 사용하며, 완료 기록 없이 종료된 워커도 포함해 최대 5회 점유합니다.
SMTP 실패 후 2·4·8·16분 간격으로 재시도하고 다섯 번째 실패는 최종 실패입니다.
다섯 번째 임대가 만료되면 `failed / delivery_unconfirmed`, SMTP 예외는
`failed / delivery_failed`로 기록합니다. 이전 임대 작업은 후속 결과를 덮어쓸 수 없습니다.
로그에는 작업 ID·시도·정해진 오류 분류·운영자만 남기며 수신 정보나 제공자 예외 본문은 남기지 않습니다.

payload는 SECRET_KEY에서 도메인을 분리해 SHA-256으로 파생한 키와 Fernet 인증 암호화를 사용합니다.
새 삭제 완료 메일은 이메일·언어만 보존하고, 결제 메일은 인사 이름·플랜명도 암호화합니다.
사용자 FK가 없으므로 삭제 후 전달할 수 있습니다. API/Worker와 DB·키 접근을 가진 신뢰할 수 있는
배포 운영자만 접근해야 하며 DB 계정·파일·로그·백업 권한도 제한해야 합니다.
브로커에는 수신자와 암호문을 넣지 않습니다.

성공 또는 발송 비활성 처리 시 암호문을 즉시 지웁니다. 나머지는 최초 예약 후 72시간 만료이며
최종 실패도 포함해 매 조회 때 만료 payload를 지웁니다. 기한 이후 발송·수동 재시도는 금지합니다.
물리적 삭제는 다음 조회 때이므로 Worker·Beat 중단 시 지연됩니다. 조회 상태를 감시하고 복구 후 실행해야 합니다.
외부 백업은 배포 환경의 접근 제한·보존 정책을 따르며 Worker가 백업까지 지우지는 못합니다.
SECRET_KEY 교체 전 대기 메일을 처리해야 합니다.

수신자 없는 불투명 중복 키·종류·상태·시도·오류·만료 시각은 과거 이벤트 재예약 방지를 위해 계속 보존합니다.
수동 재시도는 시도 횟수만 초기화하고 **최초 만료 기한을 연장하지 않습니다**.
재시도 이력 보관이 필요하면 운영자 로그를 중앙 로그 저장소에 보존합니다.
SMTP 수락 직후 워커가 종료되면 중복 전달될 수 있으므로 불확실한 실패 재처리 전 제공자 로그를 확인합니다.

### 운영 명령

저장소 루트에서 시작합니다. `list`로 조회한 64자리 ID를 `NOTIFICATION_ID`로 지정한 뒤, 재발송이 필요한 실패 건만 `retry`로 변경합니다.

```sh
cd src/backend
uv run python -m app.cli.manage_notifications list --limit 50
uv run python -m app.cli.manage_notifications retry "$NOTIFICATION_ID"
```

list는 수신 정보 없이 안전한 메타데이터만 만료 시각 내림차순으로 최대 100건 반환합니다.
retry는 이메일 비활성, 잘못된 ID, 만료/삭제/성공/생략/대기/발송 중인 작업을 거부합니다.
OS 운영자와 결과를 로그에 남기고 pending으로 커밋하면 다음 Beat 조회에서 처리합니다.
CLI는 암호 해독이나 SMTP를 수행하지 않습니다.
역할 관리 CLI처럼 배포 운영자 경계이며 앱 매니저·관리자 권한이 아닙니다.
일반 사용자·매니저·관리자 모두 타인 메일 조회/재처리 HTTP API는 제공하지 않습니다.
앱 역할을 근거로 셸·DB 접근을 부여하면 안 됩니다.

이메일 비활성 상태에서는 새 예약을 만들지 않고 기존 작업은 생략·삭제합니다.
계정 삭제는 기존 이메일 인증 코드 정책을 유지하므로 이메일 비활성 환경에서는 차단됩니다.
[회원 탈퇴](../src/backend/app/usecases/my_account/delete_account.py)는 인증 코드를 먼저 확인하고 사용자 잠금 아래에서 결제 상태와 보드 소유권을 검사합니다. 소유권 등으로 거절된 경우 유효기간 안에 같은 코드를 다시 쓸 수 있습니다. 삭제 직전에 Redis에서 다시 검증하면서 한 번만 소비합니다. 이후 DB 트랜잭션이 실패해도 이미 소비한 코드는 복구되지 않습니다.

완료된 작업 뒤의 SMTP·브로커·워커 장애가 도메인 결과를 되돌리지는 않습니다.
키 불일치 암호 해독 실패도 제한된 시도 횟수에 포함합니다.

## 오브젝트 스토리지

API와 워커는 [StorageConfig](../src/backend/app/infrastructure/object_storage/config.py)를 사용합니다.
개발 설정 예제는 `src/backend/.env.example`, Docker 설정 예제는 `docker/.env.example`에 있습니다.
로컬 파일과 S3 호환 저장소는 같은 비공개 객체 계약을 따릅니다. 설정을 바꾸면 API와 워커를 함께 재시작합니다.

### 설정

| 변수 | 의미 |
| --- | --- |
| `OBJECT_STORAGE_PROVIDER` | 기본 `local`, AWS/기타 S3는 `s3`, Cloudflare는 `r2`, Supabase는 `supabase` |
| `OBJECT_STORAGE_LOCAL_ROOT` | 절대 경로. 환경변수가 비어 있으면 src/backend/data/object-storage |
| `OBJECT_STORAGE_MAX_BYTES` | put/get 최대 크기. 기본 8 MiB, 허용 1 byte–100 MiB |
| `OBJECT_STORAGE_TIMEOUT_SECONDS` | S3 연결/읽기별 제한. 기본 10초, 허용 1–120초 |
| `OBJECT_STORAGE_S3_BUCKET` | 미리 만든 버킷 이름. 원격 필수 |
| `OBJECT_STORAGE_S3_ENDPOINT_URL` | AWS는 빈 값, R2/Supabase는 S3 엔드포인트 필수 |
| `OBJECT_STORAGE_S3_REGION` | AWS/Supabase 리전 필수. R2는 항상 auto 사용 |
| `OBJECT_STORAGE_S3_ACCESS_KEY_ID` | S3 접근 키. R2/Supabase 필수 |
| `OBJECT_STORAGE_S3_SECRET_ACCESS_KEY` | 접근 키와 한 쌍인 비밀키 |
| `OBJECT_STORAGE_S3_SESSION_TOKEN` | 명시적 키 쌍 사용 시 선택적인 AWS 임시 토큰 |
| `OBJECT_STORAGE_S3_ADDRESSING_STYLE` | auto/path/virtual. auto는 R2/Supabase에서 path, S3에서 SDK auto |

로컬은 `OBJECT_STORAGE_PROVIDER=local`만으로 시작할 수 있습니다. Docker에서는
기본 `/var/lib/b4fastapi/objects`에 API와 Celery worker가 같은 named volume을 마운트합니다.
직접 경로를 지정할 때에는 절대 경로를 사용합니다.

AWS는 `s3`를 선택하고 버킷과 리전을 지정합니다. 엔드포인트는 비워 두고,
접근 키/비밀키를 모두 비우면 SDK의 역할·환경변수·프로필 자격 증명 경로를 사용합니다.

R2는 `r2`를 선택하고 `https://ACCOUNT_ID.r2.cloudflarestorage.com`, 버킷,
R2 S3 접근 키/비밀키를 지정합니다. 엔드포인트에는 버킷 경로를 넣지 않습니다.
버킷까지 붙여 넣으면 SDK가 버킷을 중복해서 요청하므로 시작 전에 설정 오류로 거부합니다. 리전은 `auto`, addressing 기본은 `path`입니다.

Supabase는 `supabase`를 선택하고 Storage 설정에서 S3 엔드포인트·리전·S3 키를
복사합니다. 엔드포인트 예시는 `https://PROJECT_REF.storage.supabase.co/storage/v1/s3`입니다.
**anon/service-role API 키는 S3 키가 아닙니다.** 사용자별 권한은 모듈에서
확인하며 서버용 S3 키를 브라우저에 전달하지 않습니다.

개발용 에뮬레이터만 HTTP를 허용하고,
운영 엔드포인트에는 HTTPS가 필요합니다. TLS 검증은 활성 상태로 유지합니다.

### 아키텍처와 계약

`app/infrastructure/object_storage/`에서 공통 `ObjectStorage`, `ObjectMetadata`, `StoredObject`,
`StorageError`를 제공합니다. 앱 lifespan이 인스턴스를 생성/종료하며 후속 시작 단계
실패 시에도 정리합니다. `provider.py`의 `provide_object_storage`와 `provide_storage_location`이 요청별 클라이언트와 저장 위치를 제공합니다.
워커는 `worker_storage()`로 정리 작업 전용 클라이언트와 위치를 묶고 실패해도 둘을 해제합니다.
라우터/모델에서 SDK를 직접 호출하지 않습니다.

- put: 바이트와 MIME type을 저장하고 키·크기·콘텐츠 타입을 반환합니다. 동일 키는 교체합니다.
- get/stat: 크기가 제한된 바이트+메타데이터 또는 메타데이터만 읽습니다.
- delete: 없는 객체 삭제는 성공합니다. 없는 버킷/권한 오류는 실패합니다. 버전 관리가
  켜진 버킷은 이전 버전·삭제 마커가 남을 수 있으므로 물리적 완전 삭제를 보장하지 않습니다.
- 키는 512자 이하 ASCII 경로 부분집합이며 절대 경로, `..`, 빈 구간, 역슬래시와
  퍼센트 인코딩은 거부합니다. MIME type은 파라미터 없는 255자 이하 문자열입니다.
  MIME 메타데이터는 실제 파일 내용 검증을 대신하지 않습니다.
- 오류는 INVALID_INPUT/NOT_FOUND/ACCESS_DENIED/UNAVAILABLE/TOO_LARGE/CORRUPT_OBJECT/CLOSED로
  정규화합니다. 모듈에서 도메인 오류로 변환하며 원격 오류 원문·본문·비밀값은 기록하지 않습니다.
- 동기 파일/SDK I/O는 Starlette 스레드 풀에서 실행합니다. S3는 최대 3회 시도하며
  연결/읽기별 timeout을 적용합니다. 전체 작업 deadline은 아니며 취소/timeout이 쓰기를
  되돌리지 않습니다. 같은 키의 동시 쓰기는 마지막 완료 결과가 남습니다.

공개 업로드·서명 URL·공개 URL·목록 조회·대용량 multipart·ACL·버킷 생성 API는 제공하지 않습니다.
객체는 기본 비공개이며 기능별 다운로드 경로에서 현재 권한을 확인합니다.
원격 장애 때 로컬 fallback을 하지 않습니다. 서버 시작 시 `check_connection()`을 반드시
실행합니다. 로컬은 고유 임시 파일을 쓰고 읽어 내용이 일치하는지 확인한 다음 삭제합니다.
원격은 읽기 전용 HeadBucket 요청으로 기존 버킷 접근을 확인합니다. 성공은 INFO, 실패는
제공자와 정규화된 오류 코드만 ERROR 로그로 남깁니다. 비밀값·경로·엔드포인트·본문은 기록하지
않으며 실패하면 클라이언트를 닫고 서버 시작을 중단합니다.

HeadBucket은 버킷 접근 권한(AWS의 경우 일반적으로 s3:ListBucket)이 필요합니다.
성공해도 개별 객체의 쓰기/삭제 권한을 증명하지 않으므로 배포 전 별도 검증이 필요합니다.
원격 버킷에 테스트 파일을 쓰지는 않습니다. AWS 자격 증명 확인 중 역할/메타데이터 서버 요청이
발생할 수 있습니다. 팩토리를 직접 사용하는 워커는 필요하면 check_connection()을 명시적으로
호출합니다.

### 로컬 저장·운영

논리 키를 해시한 파일명으로 평면 저장합니다. 각 파일은 버전이 있는 private record로
4바이트 헤더 길이 + JSON 메타데이터 + 원본 바이트를 포함하며 Base64를 사용하지 않습니다.
임시 파일/fsync/atomic replace로 메타데이터와 본문을 함께 교체합니다. 객체 심볼릭 링크와
일반 파일이 아닌 항목은 읽지 않습니다. 루트와 상위 경로는 운영자만 수정할 수 있어야 합니다.
macOS/Linux POSIX 파일시스템을 대상으로 하며 적대적인 공유 디렉터리는 지원하지 않습니다.
atomic replace는 다중 호스트 잠금이나 전원 장애 내구성 전체를 보장하지 않습니다.

Docker의 `object_storage_data` 볼륨은 컨테이너 재생성 이후에도 유지되지만 `down -v` 등으로
볼륨을 지우면 파일도 사라집니다. 단독 워커도 같은 경로/볼륨을 사용해야 하며 로컬 볼륨은
서로 다른 서버 간 공유 저장소가 아닙니다. 파일과 DB를 별도로 백업하고 함께 복원합니다.
프런트 빌드 디렉터리나 컨테이너 임시 파일시스템에 업로드를 저장하거나 이 디렉터리를 공개
정적 경로로 마운트하지 않습니다.

제공자·버킷·경로를 바꿔도 파일은 자동으로 이전되지 않습니다. 저장 위치 지문, 참조 데이터, 실제 객체를 함께 관리합니다.

### 검증 범위

임시 로컬 디렉터리와 SDK Stubber로 경로 제한, 저장·교체·삭제, 손상과 동시 쓰기, 응답 스트림 종료 및
클라이언트 수명주기를 검사합니다. 배포 전 전용 테스트 버킷에서 최소 권한으로 put/stat/get/delete를
확인합니다. 원격 연결 확인과 쓰기·삭제 검증은 구분합니다.

S3 호환은 ACL·버전 관리 등 모든 AWS 기능의 동일 지원을 뜻하지 않습니다.
[R2 호환성](https://developers.cloudflare.com/r2/api/s3/api/),
[Supabase 호환성](https://supabase.com/docs/guides/storage/s3/compatibility),
[Supabase 인증](https://supabase.com/docs/guides/storage/s3/authentication)을 참고합니다.

### 프로필 사진 연동과 방어 정책

`0015_profile_photo` 마이그레이션은 users.profile_photo에 객체 키와 저장 위치 지문을
기록합니다. 새 사진의 profile_image_url은 버전이 있는 비공개 API 경로입니다. 기존
Base64/OAuth 사진은 자동 이전하지 않고 계속 표시합니다. 배포 전 `make db-migrate`를
실행합니다. downgrade는 관리형 API URL을 비우고 참조 컬럼을 제거하며 파일은 남깁니다.

- PUT /api/v1/auth/me/photo: 인증된 바이너리 업로드. 스트림을 최대 8 MiB로 제한하고
  실제 PNG/JPEG/WebP/GIF 형식과 1,600만 화소 제한을 확인합니다. 방향을 보정하고 최대
  512px WebP 정지 이미지로 변환하며 메타데이터를 제거합니다.
- GET /api/v1/auth/me/photo?version=...: 현재 사용자 사진만 인증 후 반환합니다.
  private/no-store·nosniff를 적용하고 버킷 주소/비밀키를 노출하지 않습니다.
- DELETE /api/v1/auth/me/photo: DB 참조를 비운 뒤 기존 파일을 정리합니다. 반복 삭제는
  성공합니다. 기존 PATCH의 사진 쓰기(null 포함)는 422로 거부하며 이름/단축키 수정은 유지합니다.

프런트는 auth hook으로 파일 바이트를 전송하고 성공한 서버 상태만 반영합니다. 계정/사진 버전별
Blob URL 하나를 설정·사이드바에서 공유하고 교체/로그아웃 시 해제합니다. 늦게 도착한 이전
계정의 이미지 응답은 무시합니다. 읽기 장애는 기본 아바타로 처리하며 로그아웃시키지 않습니다.
기존 동의 기반 최근 계정 썸네일의 저장·만료 정책은 유지합니다.

새 랜덤 키 저장 → DB 버전 비교 후 참조 교체 → 이전 파일 삭제 순서입니다. 저장 실패 시 기존
사진을 유지하고 동시 변경은 409로 거부한 뒤 실패한 업로드만 지웁니다. DB 오류 시 현재 참조를
다시 확인해 이미 커밋된 사진을 보상 삭제하지 않습니다. 응답만 유실된 경우 실제 저장은 끝났을
수 있으므로 새로고침으로 확인합니다. 파일 정리 실패는 안전한 오류 코드로 기록하고 성공한
DB 변경을 되돌리지 않습니다. 탈퇴 트랜잭션이 마지막 사진 참조를 반환해 정리합니다.

저장 위치 변경은 지문으로 감지하며 다른 버킷/로컬 경로에서 같은 키를 읽거나 지우지 않습니다.
자동 이관은 없으므로 운영자가 이전 파일을 옮기거나 사진을 교체해야 합니다. 정리는 best effort이며
작업 큐/outbox 보장은 없습니다. 강제 종료·취소·장기 장애의 고아 파일은 로그와 DB 참조를 대조해
정리해야 합니다. 전체 profile-photos 접두사에 만료를 걸면 사용 중 사진도 삭제되므로 피합니다.
503 업로드는 무한 재시도하지 않습니다. 요청량 제한은 ingress에서 적용할 수 있습니다.

### 관리자 상태

관리자 전용 `/admin/status`에는 제공자·연결 방식·포트·상태·응답 시간과 확인 시각을 반환합니다.
프로세스별 60초 캐시와 동시 요청 공유를 적용합니다. 연결 확인은 업로드 권한이나 버킷의 공개 여부를 검증하지 않습니다.
원본 오류·인증정보·호스트·버킷·리전·로컬 경로를 응답에 포함하지 않습니다.

### 보드와 캔버스 이미지 정리

[보드 대표 이미지와 커버](boards.md), [캔버스 이미지](canvases.md)는 각각 별도 소유 기록과 키 공간을 사용합니다.
삭제 예약은 부모가 사라져도 유지됩니다. [정리 유스케이스](../src/backend/app/usecases/community_cleanup/cleanup_assets.py)는
저장 위치 지문과 실제 위치, 키, 소속을 대조합니다. 불일치는 `blocked`로 남기고, 양쪽 등록부와 프로필에서
아직 참조하는 파일은 `protected`로 보존합니다.

워커는 작업을 10분간 점유하고 DB 트랜잭션 밖에서 파일을 삭제합니다. 완료 시 점유 토큰을 다시 확인하므로
기존 워커가 새 결과를 덮어쓰지 못합니다. 일시 실패는 1·2·4·8분 뒤 재시도하고 다섯 번째 실패는 `dead`로 남깁니다.
처리 전 원래 DB·볼륨·버킷 설정을 확인합니다. 아래 명령은 실제 파일을 삭제할 수 있습니다.
`--limit`은 1~100이며 `--retry-id`에는 조사한 outbox UUID를 지정합니다. 재시도 지정 후에도 일반 배치를 함께 처리합니다.

```sh
cd src/backend
uv run python -m app.cli.manage_asset_cleanup --limit 20
uv run python -m app.cli.manage_asset_cleanup --limit 20 --retry-id "$OUTBOX_ID"
```

## 알림함

로그인한 사용자는 프로필 메뉴의 `/notifications`에서 본인 알림만 조회합니다. 관리자에게도 같은 범위가 적용됩니다.
사이드바는 기존 구성을 유지하고 프로필 아래에 읽지 않은 개수를 최대 `99+`로 표시합니다.

- 0017·0018 마이그레이션으로 생성한 `inbox_notifications`에 원래 작업과 같은 트랜잭션으로 기록합니다.
  이메일용 `mail_notifications`와 분리하며 공개 생성 API나 데모 알림함은 없습니다.
- 이메일·OAuth 신규 가입, 문의, 검증한 Stripe 웹훅의 구독 시작·요금제 변경이 알림을 생성합니다.
  이메일 설정에 관계없이 동작하며 웹훅 재전송은 고유 전달 키로 중복 제거합니다. 과거 가입자에게 소급 발급하지 않습니다.
- 커밋 후 `inbox.changed` SSE로 변경만 알립니다. 본문은 전송하지 않습니다.
  재연결과 탭 복귀 시 SQL에 저장된 현재 상태를 다시 읽습니다.
- 필터·페이지를 바꿀 때는 기존 표를 유지하고 응답까지 작업 버튼을 비활성화합니다.
  헤더 체크박스는 현재 페이지만 선택합니다. 선택 읽음·삭제는 지정한 본인 알림 ID에만 적용합니다.
  전체 읽음은 마지막 조회 ID까지만 적용해 새 알림을 보존합니다.
- 상세 창을 열면 읽음 처리합니다. 삭제는 목록에서 확인을 받은 뒤 실행합니다.
  0020 마이그레이션 이후 삭제한 알림은 제목·본문·이동 경로를 비우고 전달 키를 남겨 재발행을 방지합니다.
  목록·개수·읽기에서 제외하며, 계정을 삭제하면 해당 알림도 삭제합니다.

## 문의하기

사용자는 설정의 문의하기 화면에서 비공개 텍스트 문의를 작성하고 답변을 확인합니다.
경로는 `/settings?section=support`입니다. 매니저도 본인 문의만 볼 수 있습니다.
관리자는 `/admin/inquiries`에서 전체 문의를 조회하고 답변하거나 접수·처리 중·종료 상태를 변경합니다.
데모를 켠 경우 `/demo/admin/inquiries`는 번역된 예시만 보여주며 실제 API 호출과 변경 기능은 없습니다.

[문의 라우터](../src/backend/app/routers/v1/inquiries.py)는 `/api/v1/inquiries` 아래에서 본인 목록과 작성,
`/{id}` 상세, `/{id}/messages` 답변을 처리합니다. `/admin` 전체 목록과 `/{id}/status` 변경은 관리자 전용입니다.
서버에서 권한을 검사하고 무관한 ID에는 404를 반환하며 응답에 `no-store`를 적용합니다.
제목 160자, 본문 4,000자, 대화당 메시지 200개로 제한합니다. 종료 후에는 관리자가 다시 열어야 답변할 수 있습니다.

작성·답변 요청 UUID로 재시도 중복을 방지합니다. PostgreSQL에서는 사용자와 문의를 잠가 변경을 직렬화합니다.
문의와 알림을 함께 커밋한 후 SSE로 갱신을 알립니다. 접수 시 작성자와 활성 관리자, 답변 시 상대방,
상태 변경 시 작성자에게 알립니다. 이메일 설정과 무관하며 첨부파일·외부 이메일 전달은 지원하지 않습니다.
0019 마이그레이션에서 본인 계정 삭제 시 문의도 지우고, 탈퇴한 관리자의 답변에서는 작성자 식별자를 제거합니다.

접수에 성공하면 “문의를 보냈습니다.” 토스트를 표시합니다. 작성자에게는 “추가 내용 보내기”,
관리자에게는 “답변 보내기”를 제공합니다. 실패 시 초안을 유지하고 성공 안내는 표시하지 않습니다.
