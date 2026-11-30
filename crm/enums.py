"""CRM 业务枚举的唯一来源（single source of truth）。

模型、迁移脚本与测试都从这里取值，禁止在其它文件散落字符串字面量。
入库的是下面这些**小写 ASCII 值**，中文只是注释里的业务名称，不写库。
"""

from __future__ import annotations

from enum import Enum


class MemberIdentity(str, Enum):
    """会员身份。"""

    NONE = "none"        # 非会员
    PRIMARY = "primary"  # 企业主联系人
    STAFF = "staff"      # 会员企业员工


class WechatBindStatus(str, Enum):
    """微信绑定状态。"""

    UNBOUND = "unbound"  # 未绑定
    BOUND = "bound"      # 已绑定
    REVOKED = "revoked"  # 已解绑


MEMBER_IDENTITY_VALUES: tuple[str, ...] = tuple(m.value for m in MemberIdentity)
WECHAT_BIND_STATUS_VALUES: tuple[str, ...] = tuple(w.value for w in WechatBindStatus)


def sql_value_list(values: tuple[str, ...]) -> str:
    """Render a tuple of enum values as a SQL IN-list body: ``'none', 'primary'``."""
    return ", ".join("'" + value + "'" for value in values)


def member_identity_check_sql(column: str = "member_identity") -> str:
    """CHECK 表达式：列取值必须落在 MemberIdentity 的值域内。"""
    return f"{column} IN ({sql_value_list(MEMBER_IDENTITY_VALUES)})"


def wechat_bind_status_check_sql(column: str = "wechat_bind_status") -> str:
    """CHECK 表达式：列取值必须落在 WechatBindStatus 的值域内。"""
    return f"{column} IN ({sql_value_list(WECHAT_BIND_STATUS_VALUES)})"
