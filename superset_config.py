"""Superset configuration for the Docker Compose stack.

Mounted into the container at /app/pythonpath/superset_config.py and loaded via
the SUPERSET_CONFIG_PATH environment variable. Values are pulled from the
environment (see .env) so the same image works across environments.
"""

import os

from celery.schedules import crontab


def _env(key: str, default: str = "") -> str:
    return os.environ.get(key, default)


# --- Metadata database (Postgres) -------------------------------------------
DATABASE_USER = _env("DATABASE_USER", _env("POSTGRES_USER", "superset"))
DATABASE_PASSWORD = _env("DATABASE_PASSWORD", _env("POSTGRES_PASSWORD", "superset"))
DATABASE_HOST = _env("DATABASE_HOST", "postgres")
DATABASE_PORT = _env("DATABASE_PORT", "5432")
DATABASE_DB = _env("DATABASE_DB", _env("POSTGRES_DB", "superset"))

SQLALCHEMY_DATABASE_URI = (
    f"postgresql+psycopg2://{DATABASE_USER}:{DATABASE_PASSWORD}"
    f"@{DATABASE_HOST}:{DATABASE_PORT}/{DATABASE_DB}"
)
SQLALCHEMY_TRACK_MODIFICATIONS = False

# --- Security ----------------------------------------------------------------
SECRET_KEY = _env("SUPERSET_SECRET_KEY", "CHANGE_ME")

# --- Markdown HTML sanitization ---------------------------------------------
# Keep sanitization ON, but whitelist the inline styles/classes used by the
# branded dashboard banners (definitions/theme.py:banner). Without this the
# Markdown component strips style/class and the banners render unstyled.
HTML_SANITIZATION_SCHEMA_EXTENSIONS = {
    "attributes": {"*": ["style", "className", "class"]},
    "tags": ["span", "div"],
}

# --- Global theme (best-effort on Superset 4.1.1) ----------------------------
THEME_OVERRIDES = {
    "borderRadius": 12,
    "colors": {
        "primary": {"base": "#7B61FF"},
        "secondary": {"base": "#45B7D1"},
    },
}

# --- Redis (cache + Celery) --------------------------------------------------
REDIS_HOST = _env("REDIS_HOST", "redis")
REDIS_PORT = _env("REDIS_PORT", "6379")
REDIS_CELERY_DB = 0
REDIS_RESULTS_DB = 1
REDIS_CACHE_DB = 2

CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_DEFAULT_TIMEOUT": 300,
    "CACHE_KEY_PREFIX": "superset_",
    "CACHE_REDIS_HOST": REDIS_HOST,
    "CACHE_REDIS_PORT": REDIS_PORT,
    "CACHE_REDIS_DB": REDIS_CACHE_DB,
}

DATA_CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_DEFAULT_TIMEOUT": 86400,
    "CACHE_KEY_PREFIX": "superset_data_",
    "CACHE_REDIS_HOST": REDIS_HOST,
    "CACHE_REDIS_PORT": REDIS_PORT,
    "CACHE_REDIS_DB": REDIS_CACHE_DB,
}

FILTER_STATE_CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_DEFAULT_TIMEOUT": 86400,
    "CACHE_KEY_PREFIX": "superset_filter_",
    "CACHE_REDIS_HOST": REDIS_HOST,
    "CACHE_REDIS_PORT": REDIS_PORT,
    "CACHE_REDIS_DB": REDIS_CACHE_DB,
}

EXPLORE_FORM_DATA_CACHE_CONFIG = {
    "CACHE_TYPE": "RedisCache",
    "CACHE_DEFAULT_TIMEOUT": 86400,
    "CACHE_KEY_PREFIX": "superset_explore_",
    "CACHE_REDIS_HOST": REDIS_HOST,
    "CACHE_REDIS_PORT": REDIS_PORT,
    "CACHE_REDIS_DB": REDIS_CACHE_DB,
}


# --- Async query execution (Celery + Redis results backend) -----------------
class CeleryConfig:
    broker_url = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_CELERY_DB}"
    result_backend = f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_RESULTS_DB}"
    imports = (
        "superset.sql_lab",
        "superset.tasks.scheduler",
        "superset.tasks.thumbnails",
        "superset.tasks.cache",
    )
    worker_prefetch_multiplier = 1
    task_acks_late = False
    beat_schedule = {
        "reports.scheduler": {
            "task": "reports.scheduler",
            "schedule": crontab(minute="*", hour="*"),
        },
        "reports.prune_log": {
            "task": "reports.prune_log",
            "schedule": crontab(minute=0, hour=0),
        },
    }


CELERY_CONFIG = CeleryConfig

# Store SQL Lab async query results in Redis so the web server and workers share them.
RESULTS_BACKEND = None
try:
    from cachelib.redis import RedisCache

    RESULTS_BACKEND = RedisCache(
        host=REDIS_HOST,
        port=int(REDIS_PORT),
        key_prefix="superset_results",
        db=REDIS_RESULTS_DB,
    )
except Exception:  # pragma: no cover - fall back if cachelib API differs
    RESULTS_BACKEND = None

# --- Feature flags -----------------------------------------------------------
FEATURE_FLAGS = {
    "ALERT_REPORTS": True,
    "DASHBOARD_RBAC": True,
    "EMBEDDED_SUPERSET": True,
    "GLOBAL_ASYNC_QUERIES": False,
}

# Allow the SQL Lab "Run in async mode" path to use the results backend above.
SQLLAB_CTAS_NO_LIMIT = True
