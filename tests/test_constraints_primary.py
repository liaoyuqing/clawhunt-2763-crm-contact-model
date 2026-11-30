"""AC2: 同一企业第二个 primary 被唯一索引拒绝；改为 staff 后可以插入。"""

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


def test_second_primary_in_same_company_is_rejected(migrated_db):
    """AC2 主用例：第二条 primary 撞 uq_crm_contact_company_primary。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_id = insert_company(conn, org_id=org_id)
        insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="primary"
        )
        conn.commit()

        with pytest.raises(IntegrityError) as excinfo:
            insert_contact(
                conn, org_id=org_id, company_id=company_id, member_identity="primary"
            )
        assert_constraint_violation(excinfo, "uq_crm_contact_company_primary")
        conn.rollback()


def test_primary_slot_frees_after_demoting_first_to_staff(migrated_db):
    """AC2 后半句：把第一条改成 staff 后，第二条 primary 可以插入。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_id = insert_company(conn, org_id=org_id)
        first_id = insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="primary"
        )
        conn.commit()

        with pytest.raises(IntegrityError):
            insert_contact(
                conn, org_id=org_id, company_id=company_id, member_identity="primary"
            )
        conn.rollback()

        conn.execute(
            text(
                "UPDATE crm_contact SET member_identity = 'staff' WHERE id = :id"
            ),
            {"id": first_id},
        )
        conn.commit()

        second_id = insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="primary"
        )
        conn.commit()

        rows = conn.execute(
            text(
                "SELECT id FROM crm_contact "
                "WHERE company_id = :company_id AND member_identity = 'primary' "
                "AND deleted_at IS NULL"
            ),
            {"company_id": company_id},
        ).scalars().all()
    assert rows == [second_id]


def test_each_company_can_have_its_own_primary(migrated_db):
    """唯一性限定在 company_id 上，同一 org 的两家企业各有 primary 不冲突。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_a = insert_company(conn, org_id=org_id, name="虚构会员企业 A")
        company_b = insert_company(conn, org_id=org_id, name="虚构会员企业 B")
        insert_contact(
            conn, org_id=org_id, company_id=company_a, member_identity="primary"
        )
        insert_contact(
            conn, org_id=org_id, company_id=company_b, member_identity="primary"
        )
        conn.commit()
        count = conn.execute(
            text(
                "SELECT count(*) FROM crm_contact "
                "WHERE member_identity = 'primary' AND deleted_at IS NULL"
            )
        ).scalar()
    assert count == 2


def test_soft_deleted_primary_does_not_block_new_primary(migrated_db):
    """部分唯一索引带 deleted_at IS NULL：软删除的 primary 让出名额。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_id = insert_company(conn, org_id=org_id)
        insert_contact(
            conn,
            org_id=org_id,
            company_id=company_id,
            member_identity="primary",
            deleted_at=utcnow(),
        )
        conn.commit()
        insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="primary"
        )
        conn.commit()


def test_staff_rows_do_not_consume_primary_slot(migrated_db):
    """多行 staff 与一行 primary 共存不触发索引。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_id = insert_company(conn, org_id=org_id)
        for _ in range(3):
            insert_contact(
                conn, org_id=org_id, company_id=company_id, member_identity="staff"
            )
        insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="primary"
        )
        conn.commit()
        count = conn.execute(
            text("SELECT count(*) FROM crm_contact WHERE company_id = :c"),
            {"c": company_id},
        ).scalar()
    assert count == 4


def test_promoting_staff_to_primary_when_slot_taken_is_rejected(migrated_db):
    """索引对 UPDATE 同样生效：已有 primary 时把 staff 提升为 primary 被拒。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        company_id = insert_company(conn, org_id=org_id)
        insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="primary"
        )
        staff_id = insert_contact(
            conn, org_id=org_id, company_id=company_id, member_identity="staff"
        )
        conn.commit()
        with pytest.raises(IntegrityError) as excinfo:
            conn.execute(
                text(
                    "UPDATE crm_contact SET member_identity = 'primary' "
                    "WHERE id = :id"
                ),
                {"id": staff_id},
            )
        assert_constraint_violation(excinfo, "uq_crm_contact_company_primary")
        conn.rollback()
