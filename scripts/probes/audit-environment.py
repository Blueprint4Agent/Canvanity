"""로컬 설정에서 비밀값을 제외한 실행 경계만 출력한다. 외부 연결 없음."""

import json
import sys
from pathlib import Path

from sqlalchemy.engine import make_url

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src/backend"))
from app.config.runtime import (  # noqa: E402
    application_config,
    billing_config,
    celery_config,
    database_config,
    mail_config,
    oauth_config,
    redis_config,
    storage_config,
)

url = make_url(database_config.DATABASE_URL)
print(
    json.dumps(
        {
            "database_driver": url.drivername,
            "database_local": url.host in ("localhost", "127.0.0.1", "::1", None),
            "database_port": url.port,
            "app_port": application_config.APP_PORT,
            "login": application_config.LOGIN_ENABLED,
            "email": mail_config.EMAIL_ENABLED,
            "oauth": oauth_config.OAUTH_ENABLED,
            "stripe": billing_config.STRIPE_ENABLED,
            "redis_memory": redis_config.REDIS_IN_MEMORY,
            "redis_port": redis_config.REDIS_PORT,
            "redis_db": redis_config.REDIS_DB,
            "queue_is_canvanity": celery_config.CELERY_QUEUE.startswith("canvanity"),
            "prefix_is_canvanity": celery_config.CELERY_KEY_PREFIX.startswith("canvanity"),
            "object_storage": storage_config.OBJECT_STORAGE_PROVIDER,
        },
        indent=2,
    )
)
