"""AC1: upgrade / downgrade 往返成功，alembic check 零漂移。"""

from __future__ import annotations

import io

from alembic import command
from sqlalchemy import inspect, text

EXPECTED_INDEXES = {
    "uq_crm_contact_org_unionid": {
        "unique": True,
        "columns": ["org_id", "wechat_unionid"],
        "where": ["deleted_at IS NULL", "wechat_unionid IS NOT NULL"],
    },
    "uq_crm_contact_org_mobile": {
        "unique": True,
        "columns": ["org_id", "mobile"],
        "where": ["deleted_at IS NULL", "mobile IS NOT NULL"],
    },
    "uq_crm_contact_company_primary": {
        "unique": True,
        "columns": ["company_id"],
        # PG 会把谓词规范成 ((member_identity)::text = 'primary'::text)
        "where": ["member_identity", "'primary'::text", "deleted_at IS NULL"],
    },
    "idx_crm_contact_org_company": {
        "unique": False,
        "columns": ["org_id", "company_id"],
        "where": [],
    },
    "idx_crm_contact_org_identity": {
        "unique": False,
        "columns": ["org_id", "member_identity"],
        "where": [],
    },
}


def _index_defs(engine) -> dict[str, str]:
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "select indexname, indexdef from pg_indexes "
                "where schemaname = 'public' and tablename = 'crm_contact'"
            )
        ).all()
    return {row.indexname: row.indexdef for row in rows}


def _tables(engine) -> set[str]:
    return set(inspect(engine).get_table_names())


def test_upgrade_downgrade_upgrade_roundtrip(empty_db, alembic_cfg):
    """AC1 主用例：head -> base -> head，两次结果一致。"""
    engine = empty_db
    command.upgrade(alembic_cfg, "head")
    assert {"crm_company", "crm_contact"} <= _tables(engine)
    assert "alembic_version" in _tables(engine)
    first_indexes = _index_defs(engine)
    assert set(EXPECTED_INDEXES) <= set(first_indexes)

    command.downgrade(alembic_cfg, "base")
    remaining = _tables(engine)
    assert "crm_contact" not in remaining
    assert "crm_company" not in remaining
    assert "alembic_version" in remaining

    command.upgrade(alembic_cfg, "head")
    assert _index_defs(engine) == first_indexes


def test_alembic_version_is_0002(migrated_db):
    """迁移链终点是 0002_crm_contact，down_revision 指向 0001 桩。"""
    with migrated_db.connect() as conn:
        version = conn.execute(text("select version_num from alembic_version")).scalar()
    assert version == "0002_crm_contact"


def test_alembic_check_reports_no_drift(migrated_db, alembic_cfg):
    """AC1：模型元数据与迁移后的库结构零差异。"""
    buffer = io.StringIO()
    alembic_cfg.stdout = buffer  # alembic 的 print_stdout 走 Config.stdout
    command.check(alembic_cfg)
    assert "No new upgrade operations detected" in buffer.getvalue()


def test_partial_unique_indexes_have_expected_predicates(migrated_db):
    """三个部分唯一索引的列、唯一性与 WHERE 谓词逐条核对。"""
    defs = _index_defs(migrated_db)
    for name, spec in EXPECTED_INDEXES.items():
        assert name in defs, f"missing index {name}: {sorted(defs)}"
        ddl = defs[name]
        assert ("CREATE UNIQUE INDEX" in ddl) is spec["unique"], ddl
        for column in spec["columns"]:
            assert column in ddl, (name, ddl)
        for fragment in spec["where"]:
            assert fragment in ddl, (name, fragment, ddl)
        if spec["where"]:
            assert " WHERE " in ddl, (name, ddl)


def test_foreign_keys_and_checks_are_installed(migrated_db):
    """外键与 CHECK 在 pg_constraint 里真实存在，且删除行为正确。"""
    with migrated_db.connect() as conn:
        rows = conn.execute(
            text(
                "select conname, contype, confdeltype from pg_constraint "
                "where conrelid = 'public.crm_contact'::regclass"
            )
        ).all()
    catalog = {row.conname: row for row in rows}
    assert catalog["fk_crm_contact_company"].contype == "f"
    assert catalog["fk_crm_contact_company"].confdeltype == "n"  # SET NULL
    assert catalog["fk_crm_contact_merged_into"].contype == "f"
    assert catalog["fk_crm_contact_merged_into"].confdeltype == "n"
    for check_name in (
        "ck_crm_contact_wechat_bound_unionid",
        "ck_crm_contact_identity_needs_company",
        "ck_crm_contact_mobile_e164",
        "ck_crm_contact_member_identity_enum",
        "ck_crm_contact_wechat_bind_status_enum",
    ):
        assert catalog[check_name].contype == "c"


def test_downgrade_drops_contact_objects(migrated_db, alembic_cfg):
    """只回退 0001 时 crm_contact 与其索引一起消失，企业桩还在。"""
    command.downgrade(alembic_cfg, "0001_company_stub")
    tables = _tables(migrated_db)
    assert "crm_contact" not in tables
    assert "crm_company" in tables
    with migrated_db.connect() as conn:
        left = conn.execute(
            text(
                "select count(*) from pg_indexes "
                "where schemaname = 'public' and tablename = 'crm_contact'"
            )
        ).scalar()
    assert left == 0
