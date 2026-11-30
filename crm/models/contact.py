"""``crm_contact`` — 联系人表模型（本单主交付）。

业务约束（与 Alembic 0002 迁移逐条对应，清单见 docs/constraints.md）：

1. 部分唯一索引 (org_id, wechat_unionid) WHERE deleted_at IS NULL AND wechat_unionid IS NOT NULL
2. 部分唯一索引 (org_id, mobile)         WHERE deleted_at IS NULL AND mobile IS NOT NULL
3. 部分唯一索引 (company_id)              WHERE member_identity = 'primary' AND deleted_at IS NULL
4. CHECK wechat_bind_status = 'bound' 时 wechat_unionid 必须非空
5. CHECK member_identity <> 'none' 时 company_id 必须非空
6. CHECK mobile 必须为空或匹配 E.164（数据库层兜底，清洗在 crm.phone）
7. CHECK member_identity / wechat_bind_status 取值必须在 crm.enums 定义的值域内
8. FK company_id -> crm_company(id) ON DELETE SET NULL
9. FK merged_into_id -> crm_contact(id) ON DELETE SET NULL（自引用）
10. 普通索引 (org_id, company_id) 与 (org_id, member_identity)
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from crm.enums import (
    MemberIdentity,
    WechatBindStatus,
    member_identity_check_sql,
    wechat_bind_status_check_sql,
)
from crm.models.base import Base, PublicFieldsMixin
from crm.phone import E164_PATTERN

# --- 约束表达式：迁移脚本 0002 内联了同一份 SQL，改这里必须同时改迁移 ---

CK_MOBILE_E164 = "mobile IS NULL OR mobile ~ '" + E164_PATTERN + "'"
CK_WECHAT_BOUND = "NOT (wechat_bind_status = 'bound' AND wechat_unionid IS NULL)"
CK_IDENTITY_NEEDS_COMPANY = "NOT (member_identity <> 'none' AND company_id IS NULL)"


class CrmContact(PublicFieldsMixin, Base):
    """联系人。线索联系人允许 company_id 为空，会员身份非 none 时必须有企业。"""

    __tablename__ = "crm_contact"

    company_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "crm_company.id",
            name="fk_crm_contact_company",
            ondelete="SET NULL",
        ),
        nullable=True,
        doc="所属企业；未关联企业的线索联系人为空。企业删除时置空而非级联删人",
    )
    name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="姓名（必填）",
    )
    title: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        doc="职务",
    )
    mobile: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
        doc="手机号，E.164 形式（+8613800000001），入库前由 crm.phone 规范化",
    )
    email: Mapped[str | None] = mapped_column(
        String(120),
        nullable=True,
        doc="邮箱",
    )
    member_identity: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'none'"),
        doc="会员身份：none/primary/staff，取值见 crm.enums.MemberIdentity",
    )
    wechat_unionid: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        doc="微信 UnionID（开放平台主体下唯一）",
    )
    wechat_openid: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        doc="小程序 openid（单小程序内唯一，跨小程序不唯一）",
    )
    wechat_bind_status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        server_default=text("'unbound'"),
        doc="微信绑定状态：unbound/bound/revoked，取值见 crm.enums.WechatBindStatus",
    )
    wechat_bound_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="最近一次绑定成功时间",
    )
    merged_into_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey(
            "crm_contact.id",
            name="fk_crm_contact_merged_into",
            ondelete="SET NULL",
        ),
        nullable=True,
        doc="重复联系人合并后指向保留记录；为空表示未合并",
    )

    merged_into: Mapped[CrmContact | None] = relationship(
        "CrmContact",
        remote_side="CrmContact.id",
        foreign_keys=[merged_into_id],
        uselist=False,
        doc="自引用：被合并到的目标联系人",
    )

    __table_args__ = (
        CheckConstraint(
            member_identity_check_sql(),
            name="ck_crm_contact_member_identity_enum",
        ),
        CheckConstraint(
            wechat_bind_status_check_sql(),
            name="ck_crm_contact_wechat_bind_status_enum",
        ),
        CheckConstraint(CK_MOBILE_E164, name="ck_crm_contact_mobile_e164"),
        CheckConstraint(CK_WECHAT_BOUND, name="ck_crm_contact_wechat_bound_unionid"),
        CheckConstraint(
            CK_IDENTITY_NEEDS_COMPANY,
            name="ck_crm_contact_identity_needs_company",
        ),
        Index(
            "uq_crm_contact_org_unionid",
            "org_id",
            "wechat_unionid",
            unique=True,
            postgresql_where=text(
                "deleted_at IS NULL AND wechat_unionid IS NOT NULL"
            ),
        ),
        Index(
            "uq_crm_contact_org_mobile",
            "org_id",
            "mobile",
            unique=True,
            postgresql_where=text("deleted_at IS NULL AND mobile IS NOT NULL"),
        ),
        Index(
            "uq_crm_contact_company_primary",
            "company_id",
            unique=True,
            postgresql_where=text(
                "member_identity = 'primary' AND deleted_at IS NULL"
            ),
        ),
        Index("idx_crm_contact_org_company", "org_id", "company_id"),
        Index("idx_crm_contact_org_identity", "org_id", "member_identity"),
    )

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"<CrmContact id={self.id} org_id={self.org_id} identity={self.member_identity}>"
