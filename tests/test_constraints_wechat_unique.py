"""AC4: 同一 org 两条未删除联系人共用 unionid 被拒，不同 org 可共存。"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.helpers import (
    assert_constraint_violation,
    insert_contact,
    utcnow,
)


def test_same_unionid_in_same_org_is_rejected(migrated_db):
    """AC4 主用例：撞 uq_crm_contact_org_unionid。"""
    org_id = uuid.uuid4()
    unionid = "unionid-fictional-shared-01"
    with migrated_db.connect() as conn:
        insert_contact(conn, org_id=org_id, wechat_unionid=unionid, wechat_bind_status="bound")
        conn.commit()
        with pytest.raises(IntegrityError) as excinfo:
            insert_contact(conn, org_id=org_id, wechat_unionid=unionid, wechat_bind_status="bound")
        assert_constraint_violation(excinfo, "uq_crm_contact_org_unionid")
        conn.rollback()


def test_same_unionid_in_different_orgs_is_allowed(migrated_db):
    """AC4 后半句：唯一性按 org_id 隔离。"""
    unionid = "unionid-fictional-shared-02"
    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    with migrated_db.connect() as conn:
        insert_contact(conn, org_id=org_a, wechat_unionid=unionid, wechat_bind_status="bound")
        insert_contact(conn, org_id=org_b, wechat_unionid=unionid, wechat_bind_status="bound")
        conn.commit()
        rows = conn.execute(
            text(
                "SELECT count(*) FROM crm_contact WHERE wechat_unionid = :u"
            ),
            {"u": unionid},
        ).scalar()
    assert rows == 2


def test_soft_deleted_unionid_can_be_reused(migrated_db):
    """部分唯一索引带 deleted_at IS NULL：软删除后同一 unionid 可再次绑定。"""
    org_id = uuid.uuid4()
    unionid = "unionid-fictional-reuse-01"
    with migrated_db.connect() as conn:
        insert_contact(conn, org_id=org_id, wechat_unionid=unionid, wechat_bind_status="bound", deleted_at=utcnow())
        conn.commit()
        insert_contact(conn, org_id=org_id, wechat_unionid=unionid, wechat_bind_status="bound")
        conn.commit()
        live = conn.execute(
            text(
                "SELECT count(*) FROM crm_contact "
                "WHERE wechat_unionid = :u AND deleted_at IS NULL"
            ),
            {"u": unionid},
        ).scalar()
    assert live == 1


def test_multiple_null_unionids_are_allowed(migrated_db):
    """本轮不要求绑定：unionid 为空的行可以有多条（IS NOT NULL 谓词）。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        for _ in range(3):
            insert_contact(conn, org_id=org_id)
        conn.commit()
        count = conn.execute(
            text("SELECT count(*) FROM crm_contact WHERE org_id = :o"),
            {"o": org_id},
        ).scalar()
    assert count == 3


def test_same_mobile_in_same_org_is_rejected(migrated_db):
    """同一 org 两条未删除联系人共用手机号 -> uq_crm_contact_org_mobile。"""
    org_id = uuid.uuid4()
    mobile = "+8613800000011"
    with migrated_db.connect() as conn:
        insert_contact(conn, org_id=org_id, mobile=mobile)
        conn.commit()
        with pytest.raises(IntegrityError) as excinfo:
            insert_contact(conn, org_id=org_id, mobile=mobile)
        assert_constraint_violation(excinfo, "uq_crm_contact_org_mobile")
        conn.rollback()


def test_same_mobile_in_different_orgs_is_allowed(migrated_db):
    """手机号唯一性同样按 org 隔离。"""
    mobile = "+8613800000012"
    org_a, org_b = uuid.uuid4(), uuid.uuid4()
    with migrated_db.connect() as conn:
        insert_contact(conn, org_id=org_a, mobile=mobile)
        insert_contact(conn, org_id=org_b, mobile=mobile)
        conn.commit()
