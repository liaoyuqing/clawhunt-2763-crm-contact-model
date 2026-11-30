"""Declarative base plus the public column contract shared by every CRM table.

统一公共字段（产品技术约定）：id(UUID) / org_id / site_id / created_at /
created_by / updated_at / deleted_at（软删除）。金额字段统一以「分」存整数，
本表不涉及金额。
"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base. ``Base.metadata`` is what Alembic autogenerate compares."""


class PublicFieldsMixin:
    """公共字段 Mixin，供 crm_company / crm_contact 等业务表复用。"""

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        doc="主键，应用侧生成 UUID4",
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        nullable=False,
        doc="所属组织（租户）ID，多租户隔离的最小粒度",
    )
    site_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        doc="所属站点 ID，未归属站点时为空",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        doc="创建时间（带时区）",
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        nullable=True,
        doc="创建人用户 ID，系统任务写入时为空",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        doc="最后更新时间（带时区），ORM 更新时自动刷新",
    )
    deleted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="软删除时间；NULL 表示未删除，所有部分唯一索引都以它为前提",
    )
