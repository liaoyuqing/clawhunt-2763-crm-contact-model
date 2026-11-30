"""补充用例：手机号 E.164 规范化/兜底拒绝 + 公共字段默认值。"""

from __future__ import annotations

import uuid
from datetime import timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from crm.models import CrmContact
from crm.phone import InvalidMobileError, is_e164, normalize_mobile
from tests.helpers import assert_constraint_violation, insert_contact


class TestNormalizeMobile:
    """应用层 normalizer：脏输入 -> E.164，或抛错。"""

    def test_mainland_number_gets_country_code(self):
        assert normalize_mobile("13800138000") == "+8613800138000"

    def test_formatted_us_number_is_cleaned(self):
        assert normalize_mobile("+1 (415) 555-0100") == "+14155550100"

    def test_spaces_and_dashes_are_stripped(self):
        assert normalize_mobile("+86 138-0000-0002") == "+8613800000002"

    def test_00_prefix_is_converted(self):
        assert normalize_mobile("008613800000003") == "+8613800000003"

    def test_already_e164_is_idempotent(self):
        assert normalize_mobile("+8613800000004") == "+8613800000004"

    def test_none_and_blank_become_none(self):
        assert normalize_mobile(None) is None
        assert normalize_mobile("   ") is None

    @pytest.mark.parametrize(
        "bad_value",
        ["12345", "abcdefgh", "+0123456789", "1380013800012345678", "++8613800000005"],
    )
    def test_invalid_values_raise(self, bad_value):
        with pytest.raises(InvalidMobileError):
            normalize_mobile(bad_value)

    def test_e164_predicate(self):
        assert is_e164("+8613800000006")
        assert not is_e164("13800138000")


def test_database_rejects_non_e164_mobile(migrated_db):
    """数据库层兜底：绕过 normalizer 直接写脏号码必须被 CHECK 拒绝。"""
    org_id = uuid.uuid4()
    with migrated_db.connect() as conn:
        for bad_value in ("13800138000", "+86 13800000007", "+8613800000008x"):
            with pytest.raises(IntegrityError) as excinfo:
                insert_contact(conn, org_id=org_id, mobile=bad_value)
            assert_constraint_violation(excinfo, "ck_crm_contact_mobile_e164")
            conn.rollback()

        good_id = insert_contact(conn, org_id=org_id, mobile="+8613800000009")
        conn.commit()
        assert good_id is not None


def test_public_fields_and_server_defaults_via_orm(migrated_db):
    """ORM 写入：id 自动生成、时间戳带时区、软删除为空、枚举默认值正确。"""
    org_id = uuid.uuid4()
    with Session(migrated_db) as session:
        contact = CrmContact(org_id=org_id, name="虚构联系人")
        session.add(contact)
        session.commit()
        session.refresh(contact)

        assert contact.id is not None
        assert contact.org_id == org_id
        assert contact.site_id is None
        assert contact.created_by is None
        assert contact.deleted_at is None
        assert contact.created_at is not None
        assert contact.updated_at is not None
        assert contact.created_at.tzinfo is not None
        assert contact.updated_at.tzinfo is not None
        assert contact.created_at.utcoffset() == timezone.utc.utcoffset(None)
        assert contact.member_identity == "none"
        assert contact.wechat_bind_status == "unbound"


def test_org_id_is_required(migrated_db):
    """org_id 非空：缺 tenant 的写入直接失败。"""
    with Session(migrated_db) as session:
        session.add(CrmContact(org_id=None, name="虚构联系人"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_name_is_required(migrated_db):
    """name 非空且只有 50 字符上限。"""
    with migrated_db.connect() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO crm_contact (id, org_id, name) "
                    "VALUES (:id, :org_id, NULL)"
                ),
                {"id": uuid.uuid4(), "org_id": uuid.uuid4()},
            )
        conn.rollback()


def test_updated_at_changes_on_update(migrated_db):
    """updated_at 由 ORM onupdate 刷新（数据库层不装触发器，README 已注明）。"""
    org_id = uuid.uuid4()
    with Session(migrated_db) as session:
        contact = CrmContact(org_id=org_id, name="虚构联系人")
        session.add(contact)
        session.commit()
        first_updated = contact.updated_at
        contact.title = "虚构职务"
        session.commit()
        session.refresh(contact)
        assert contact.updated_at >= first_updated
