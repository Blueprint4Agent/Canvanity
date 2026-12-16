# DB 백업 및 복구 런북

[배포 업데이트](../../notes/deployment.md#4-운영업데이트복구) 전에 대상 DB와 현재 revision을 확인합니다.
에셋과 프로필 사진을 보관하는 객체 저장소도 같은 시점 기준으로 별도 백업하세요.
복구할 때는 쓰기 요청과 워커를 멈추고, 격리된 DB에서 복원한 뒤 대상 환경을 확인하세요.
아래 명령은 저장소 루트에서 실행합니다. 외부 PostgreSQL은 암호 파일 등으로 인증합니다.

## 1) PostgreSQL 백업

### 1.1 로컬 docker postgres

```bash
mkdir -p docker/artifacts/db-backups
docker compose --env-file docker/.env -f docker/docker-compose.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > docker/artifacts/db-backups/template-$(date +%Y%m%d-%H%M%S).dump
```

### 1.2 외부 postgres

```bash
pg_dump \
  -h <db_host> \
  -p 5432 \
  -U <db_user> \
  -d <db_name> \
  -Fc \
  > <db_name>-$(date +%Y%m%d-%H%M%S).dump
```

## 2) PostgreSQL 복구

`--clean`은 복구 대상의 기존 객체를 삭제합니다. 연결할 데이터베이스와 백업 파일을 먼저 확인하세요.

### 2.1 로컬 docker postgres로 복구

```bash
docker compose --env-file docker/.env -f docker/docker-compose.yml exec -T postgres sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --no-privileges' < docker/artifacts/db-backups/<backup_file>.dump
```

### 2.2 외부 postgres로 복구

```bash
pg_restore \
  -h <db_host> \
  -p 5432 \
  -U <db_user> \
  -d <db_name> \
  --clean \
  --if-exists \
  --no-owner \
  --no-privileges \
  <backup_file>.dump
```

## 3) SQLite 백업과 복구

로컬 기본값은 `src/backend/app/template.db`입니다. 다른 `DB_NAME`을 사용한다면 실제 경로로 바꿉니다.
Docker 환경에서는 [SQLite 볼륨 이전 절차](../../notes/deploy.md#sqlite-영속성과-기존-배포)를 따르세요.

```bash
mkdir -p docker/artifacts/db-backups
backup="docker/artifacts/db-backups/template-$(date +%Y%m%d-%H%M%S).db"
sqlite3 src/backend/app/template.db ".backup '$backup'"
sqlite3 "$backup" "PRAGMA integrity_check;"
```

복구 시 일관성 검사 결과가 `ok`인 백업을 선택해 새 파일로 복원합니다.

```bash
sqlite3 docker/artifacts/db-backups/restored.db ".restore '$backup'"
```

## 4) 복구 후 확인

1. 복구된 DB를 가리키도록 연결 설정을 조정하고 계정, 보드, 캔버스와 파일 참조를 확인합니다.
2. 아래 절차로 복구한 스키마 버전과 현재 릴리스의 마이그레이션 상태를 확인합니다.
3. 스테이징에서 앱 기동과 API 읽기·쓰기, 워커를 확인한 뒤 운영 트래픽을 재개합니다.

운영 백업은 암호화해 보관하고 환경별 보관 기간과 정기 복구 검증 일정을 관리하세요.

## 마이그레이션 롤포워드

공유 환경에서는 실패한 배포의 자동 재시도를 중지하고 이전 버전으로 내리기 전에
실패한 revision과 민감정보를 가린 SQL·로그를 확보하세요. 대상과 백업을 확인한 뒤
`src/backend`에서 실행합니다.

```bash
uv run alembic current
uv run alembic heads
uv run alembic history --verbose
```

| 실패 유형 | 확인할 항목 |
| --- | --- |
| 이력 오류 | 중복 revision, 잘못된 `down_revision`, 식별자 길이 |
| DDL 충돌 | 테이블·열·인덱스의 실제 상태와 중간 적용 여부 |
| 데이터 변환 | 제약조건, 타입, 필드 길이 |
| 운영 오류 | DB 권한, 잠금 대기 시간, 연결 상태 |

이미 운영에 적용한 revision을 삭제하거나 이름을 바꾸지 마세요. 데이터 변경은 기존 데이터를
보존하고 재시도할 수 있게 작성합니다. 가능하면 보정용 revision을 추가합니다.
예를 들어 아직 적용되지 않은 revision이 `alembic_version.version_num`의 32자 제한을
넘으면 `NNNN_snake_case`로 줄이고 이를 참조하는 후속 `down_revision`도 맞춥니다.

검증 환경에서 수정 사항을 먼저 확인한 뒤 같은 릴리스로 다음 명령을 실행합니다.

```bash
uv run alembic upgrade head
uv run alembic current
uv run python -m pytest tests/test_smoke.py
```

실제 스키마와 기대한 head가 일치하고 앱 시작 로그에
`Database schema migration check complete (target=head).`가 표시되는지 확인합니다.
배포 대상의 준비 상태와 주요 API도 별도로 검사하세요.
