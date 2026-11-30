"""AC3: wechat_bind_status=bound 且 wechat_unionid 为空被 CHECK 拒绝。

同一文件覆盖另一条 CHECK（member_identity 非 none 时 company_id 必填）、
两条枚举值域 CHECK，以及自引用外键的 ON DELETE SET NULL 行为。
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from tests.helpers import (
    assert_constraint_violation,
    insert_company,
    insert_contact,
    utcnow,
)


def test_bound_without_unionid_is_rejected(migrated_db):
    """AC3 主用例：bound + NULL unionid -> ck_crm_contact_wechat_bound_unionid。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        with pytest.raises(IntegrityError) as excinfo:
            insert_contact(
                conn,
                org_id=org_id,
                wechat_bind_status="bound",
                wechat_unionid=None,
                wechat_bound_at=utcnow(),
            )
        assert_constraint_violation(
            excinfo, "ck_crm_contact_wechat_bound_unionid"
        )
        conn.rollback()


def test_bound_with_unionid_is_accepted(migrated_db):
    """bound + 有 unionid 合法。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        contact_id = insert_contact(
            conn,
            org_id=org_id,
            wechat_bind_status="bound",
            wechat_unionid="unionid-fictional-0001",
            wechat_bound_at=utcnow(),
        )
        conn.commit()
        status = conn.execute(
            text("SELECT wechat_bind_status FROM crm_contact WHERE id = :id"),
            {"id": contact_id},
        ).scalar()
    assert status == "bound"


def test_revoked_with_or_without_unionid_is_accepted(migrated_db):
    """解绑后允许保留历史 unionid，也允许为空。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        insert_contact(
            conn,
            org_id=org_id,
            wechat_bind_status="revoked",
            wechat_unionid="unionid-fictional-0002",
        )
        insert_contact(conn, org_id=org_id, wechat_bind_status="revoked")
        conn.commit()


def test_non_member_identity_requires_company(migrated_db):
    """member_identity 非 none 而 company_id 为空 -> ck_crm_contact_identity_needs_company。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        for identity in ("primary", "staff"):
            with pytest.raises(IntegrityError) as excinfo:
                insert_contact(
                    conn, org_id=org_id, member_identity=identity, company_id=None
                )
            assert_constraint_violation(
                excinfo, "ck_crm_contact_identity_needs_company"
            )
            conn.rollback()


def test_lead_contact_without_company_is_allowed(migrated_db):
    """线索联系人：member_identity=none 且无企业，合法。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        contact_id = insert_contact(
            conn, org_id=org_id, member_identity="none", company_id=None
        )
        conn.commit()
        assert contact_id is not None


def test_member_identity_enum_is_enforced(migrated_db):
    """值域外取值（如中文、vip）被 CHECK 拒绝，证明枚举值只有三档。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_id = insert_company(conn, org_id=org_id)
        for bad_value in ("vip", "会员", "NONE"):
            with pytest.raises(IntegrityError) as excinfo:
                insert_contact(
                    conn,
                    org_id=org_id,
                    company_id=company_id,
                    member_identity=bad_value,
                )
            assert_constraint_violation(
                excinfo, "ck_crm_contact_member_identity_enum"
            )
            conn.rollback()


def test_wechat_bind_status_enum_is_enforced(migrated_db):
    """绑定状态只能是 unbound/bound/revoked。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        for bad_value in ("linked", "未绑定", "BOUND"):
            with pytest.raises(IntegrityError) as excinfo:
                insert_contact(
                    conn, org_id=org_id, wechat_bind_status=bad_value
                )
            assert_constraint_violation(
                excinfo, "ck_crm_contact_wechat_bind_status_enum"
            )
            conn.rollback()


def test_merged_into_is_set_null_when_target_deleted(migrated_db):
    """自引用外键 ON DELETE SET NULL：目标联系人删除后合并指针置空。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        target_id = insert_contact(conn, org_id=org_id, name="虚构保留记录")
        merged_id = insert_contact(
            conn, org_id=org_id, name="虚构重复记录", merged_into_id=target_id
        )
        conn.commit()
        conn.execute(
            text("DELETE FROM crm_contact WHERE id = :id"),
            {"id": target_id},
        )
        conn.commit()
        pointer = conn.execute(
            text("SELECT merged_into_id FROM crm_contact WHERE id = :id"),
            {"id": merged_id},
        ).scalar()
    assert pointer is None
