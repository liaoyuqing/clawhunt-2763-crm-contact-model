"""0002: crm_contact — contact table with E.164 mobile and WeChat identity.

约束表达式在本文件内联（按 0002 时刻冻结），只有枚举取值列表从 crm.enums 取，
保证值域只定义一次。清单与 docs/constraints.md 一致。

Revision ID: 0002_crm_contact
Revises: 0001_company_stub
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from crm.enums import member_identity_check_sql, wechat_bind_status_check_sql
from crm.phone import E164_PATTERN

revision: str = "0002_crm_contact"
down_revision: Union[str, None] = "0001_company_stub"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crm_contact",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("org_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("site_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("company_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("title", sa.String(length=50), nullable=True),
        sa.Column("mobile", sa.String(length=16), nullable=True),
        sa.Column("email", sa.String(length=120), nullable=True),
        sa.Column(
            "member_identity",
            sa.String(length=20),
            server_default=sa.text("'none'"),
            nullable=False,
        ),
        sa.Column("wechat_unionid", sa.String(length=64), nullable=True),
        sa.Column("wechat_openid", sa.String(length=64), nullable=True),
        sa.Column(
            "wechat_bind_status",
            sa.String(length=20),
            server_default=sa.text("'unbound'"),
            nullable=False,
        ),
        sa.Column("wechat_bound_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("merged_into_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.CheckConstraint(
            member_identity_check_sql(),
            name="ck_crm_contact_member_identity_enum",
        ),
        sa.CheckConstraint(
            wechat_bind_status_check_sql(),
            name="ck_crm_contact_wechat_bind_status_enum",
        ),
        sa.CheckConstraint(
            "mobile IS NULL OR mobile ~ '" + E164_PATTERN + "'",
            name="ck_crm_contact_mobile_e164",
        ),
        sa.CheckConstraint(
            "NOT (wechat_bind_status = 'bound' AND wechat_unionid IS NULL)",
            name="ck_crm_contact_wechat_bound_unionid",
        ),
        sa.CheckConstraint(
            "NOT (member_identity <> 'none' AND company_id IS NULL)",
            name="ck_crm_contact_identity_needs_company",
        ),
        sa.ForeignKeyConstraint(
            ["company_id"],
            ["crm_company.id"],
            name="fk_crm_contact_company",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["merged_into_id"],
            ["crm_contact.id"],
            name="fk_crm_contact_merged_into",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_crm_contact_org_company",
        "crm_contact",
        ["org_id", "company_id"],
        unique=False,
    )
    op.create_index(
        "idx_crm_contact_org_identity",
        "crm_contact",
        ["org_id", "member_identity"],
        unique=False,
    )
    op.create_index(
        "uq_crm_contact_org_unionid",
        "crm_contact",
        ["org_id", "wechat_unionid"],
        unique=True,
        postgresql_where=sa.text(
            "deleted_at IS NULL AND wechat_unionid IS NOT NULL"
        ),
    )
    op.create_index(
        "uq_crm_contact_org_mobile",
        "crm_contact",
        ["org_id", "mobile"],
        unique=True,
        postgresql_where=sa.text("deleted_at IS NULL AND mobile IS NOT NULL"),
    )
    op.create_index(
        "uq_crm_contact_company_primary",
        "crm_contact",
        ["company_id"],
        unique=True,
        postgresql_where=sa.text(
            "member_identity = 'primary' AND deleted_at IS NULL"
        ),
    )


def downgrade() -> None:
    op.drop_index("uq_crm_contact_company_primary", table_name="crm_contact")
    op.drop_index("uq_crm_contact_org_mobile", table_name="crm_contact")
    op.drop_index("uq_crm_contact_org_unionid", table_name="crm_contact")
    op.drop_index("idx_crm_contact_org_identity", table_name="crm_contact")
    op.drop_index("idx_crm_contact_org_company", table_name="crm_contact")
    op.drop_table("crm_contact")
