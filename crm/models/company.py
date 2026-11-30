"""Minimal ``crm_company`` stub.

企业表的正式迁移由兄弟工单交付。本单只落一张「够用」的最小表，
目的是让 crm_contact.company_id 的外键、以及「同一企业至多一名 primary」
的部分唯一索引能被真实建起来并测到，不引入企业域的业务字段。
对接点见 README「已知边界与对接点」。
"""

from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from crm.models.base import Base, PublicFieldsMixin


class CrmCompany(PublicFieldsMixin, Base):
    """企业表桩：id / org_id / name + 公共字段。"""

    __tablename__ = "crm_company"

    name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="企业名称（虚构测试数据）",
    )

    def __repr__(self) -> str:  # pragma: no cover - 调试用
        return f"<CrmCompany id={self.id} org_id={self.org_id}>"
