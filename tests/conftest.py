"""pytest fixtures: a real embedded PostgreSQL 16, one database, schema-per-test.

为什么不用 SQLite：本单的约束核心是**部分唯一索引**（``WHERE deleted_at IS NULL``
之类）与多列 CHECK 的组合，SQLite 既没有部分唯一索引语义，也没有等价的
CHECK + 唯一约束交互，跑起来会假通过。所以每个测试都连 pgserver 起的
真实 PostgreSQL 16 实例（本机无系统 PG，pgserver 是 pip 装的便携发行版）。
"""

from __future__ import annotations

from pathlib import Path

import pgserver
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.pool import NullPool

ROOT = Path(__file__).resolve().parents[1]
TEST_DB = "crm_contact_test"


def _sqlalchemy_url(pgserver_uri: str) -> str:
    """pgserver 给的是 libpq 风格 ``postgresql://``；本项目统一走 psycopg 3。"""
    if pgserver_uri.startswith("postgresql+psycopg://"):
        return pgserver_uri
    assert pgserver_uri.startswith("postgresql://"), pgserver_uri
    return "postgresql+psycopg://" + pgserver_uri[len("postgresql://") :]


@pytest.fixture(scope="session")
def pg_server(tmp_path_factory):
    """整个测试会话共用一个 pgserver 实例（启动约 4s，逐测试重启太慢）。"""
    data_dir = tmp_path_factory.mktemp("pgdata")
    server = pgserver.get_server(str(data_dir), cleanup_mode="stop")
    try:
        yield server
    finally:
        server.cleanup()


@pytest.fixture(scope="session")
def database_url(pg_server):
    """建独立测试库，返回它的 SQLAlchemy URL。"""
    admin_url = _sqlalchemy_url(pg_server.get_uri())
    engine = create_engine(admin_url, isolation_level="AUTOCOMMIT", poolclass=NullPool)
    try:
        with engine.connect() as conn:
            exists = conn.execute(
                text("select 1 from pg_database where datname = :name"),
                {"name": TEST_DB},
            ).scalar()
            if not exists:
                conn.execute(text(f'CREATE DATABASE "{TEST_DB}"'))
    finally:
        engine.dispose()
    return admin_url.rsplit("/", 1)[0] + "/" + TEST_DB


@pytest.fixture()
def empty_db(database_url):
    """每个测试一个干净的 public schema：迁移从零开始跑。"""
    engine = create_engine(database_url, poolclass=NullPool)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def alembic_cfg(database_url):
    """指向临时库的 Alembic 配置（URL 不落盘）。"""
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", database_url)
    return cfg


@pytest.fixture()
def migrated_db(empty_db, alembic_cfg):
    """已完成 alembic upgrade head 的库。"""
    command.upgrade(alembic_cfg, "head")
    return empty_db
