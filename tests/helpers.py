"""Shared test helpers: 虚构数据插入 + 约束名断言。"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import text

CONTACT_COLUMNS = (
    "id",
    "org_id",
    "site_id",
    "created_by",
    "deleted_at",
    "company_id",
    "name",
    "title",
    "mobile",
    "email",
    "member_identity",
    "wechat_unionid",
    "wechat_openid",
    "wechat_bind_status",
    "wechat_bound_at",
    "merged_into_id",
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def insert_company(conn, *, org_id: uuid.UUID, name: str = "虚构会员企业") -> uuid.UUID:
    """插入一行最小企业桩，返回 id。"""
    company_id = uuid.uuid4()
    conn.execute(
        text(
            "INSERT INTO crm_company (id, org_id, name) "
            "VALUES (:id, :org_id, :name)"
        ),
        {"id": company_id, "org_id": org_id, "name": name},
    )
    return company_id


def insert_contact(conn, *, org_id: uuid.UUID, **overrides) -> uuid.UUID:
    """插入一行联系人，未指定的列取列默认值；返回 id。"""
    values: dict[str, object] = {
        "id": uuid.uuid4(),
        "org_id": org_id,
        "site_id": None,
        "created_by": None,
        "deleted_at": None,
        "company_id": None,
        "name": "虚构联系人",
        "title": None,
        "mobile": None,
        "email": None,
        "member_identity": "none",
        "wechat_unionid": None,
        "wechat_openid": None,
        "wechat_bind_status": "unbound",
        "wechat_bound_at": None,
        "merged_into_id": None,
    }
    values.update(overrides)
    columns = ", ".join(CONTACT_COLUMNS)
    params = ", ".join(":" + column for column in CONTACT_COLUMNS)
    conn.execute(
        text(f"INSERT INTO crm_contact ({columns}) VALUES ({params})"),
        values,
    )
    return values["id"]


def violated_constraint(error: BaseException) -> str | None:
    """从 psycopg3 异常里取被违反的约束名。"""
    orig = getattr(error, "orig", None)
    diag = getattr(orig, "diag", None)
    return getattr(diag, "constraint_name", None)


def assert_constraint_violation(excinfo, expected_name: str) -> None:
    """断言触发的是预期的那一条约束（而不是碰巧另一个错误）。"""
    error = excinfo.value
    actual = violated_constraint(error)
    assert actual == expected_name, (
        f"expected constraint {expected_name!r}, got {actual!r}: {error}"
    )
