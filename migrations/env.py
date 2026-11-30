"""Alembic environment: offline/online runs against PostgreSQL 16.

URL 解析顺序：``CRM_DATABASE_URL`` 环境变量 > ``alembic.ini`` 的 sqlalchemy.url。
测试通过 ``Config.set_main_option`` 注入 pgserver 临时实例的 URL。
"""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from crm.models import Base  # noqa: E402  导入即注册全部表
import crm.models.company  # noqa: E402,F401
import crm.models.contact  # noqa: E402,F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _database_url() -> str:
    """环境变量优先，其次 alembic.ini；不把口令写进仓库。"""
    return os.environ.get("CRM_DATABASE_URL") or config.get_main_option(
        "sqlalchemy.url", ""
    )


def run_migrations_offline() -> None:
    """离线模式：只渲染 SQL，不连库（alembic upgrade --sql）。"""
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """在线模式：连真实 PostgreSQL 执行迁移。"""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _database_url()
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            include_schemas=False,
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
