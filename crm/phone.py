"""手机号 E.164 规范化（应用层 normalizer）。

策略：数据库只做兜底拒绝（CHECK），入库前必须已经是 E.164。
本模块负责把用户输入/第三方回调里的脏号码清洗成 ``+<国家码><号码>``：

* 去掉空格、``-``、``(``、``)``、``.``；
* 前导 ``00`` 视为国际前缀，转成 ``+``；
* 纯数字 11 位且以 1 开头时按中国大陆号码补 ``+86``；
* 结果必须匹配 ``^\\+[1-9][0-9]{7,14}$``，否则抛 ValueError。

示例::

    >>> normalize_mobile("13800138000")
    '+8613800138000'
    >>> normalize_mobile("+1 (415) 555-0100")
    '+14155550100'
"""

from __future__ import annotations

import re

E164_PATTERN = r"^\+[1-9][0-9]{7,14}$"
E164_RE = re.compile(E164_PATTERN)

_SEPARATORS = re.compile(r"[\s\-()./]")


class InvalidMobileError(ValueError):
    """号码无法规范化成 E.164。"""


def is_e164(value: str) -> bool:
    """是否已经是合法 E.164 字符串。"""
    return bool(E164_RE.match(value))


def normalize_mobile(value: str | None, default_country_code: str = "86") -> str | None:
    """把输入清洗成 E.164；``None``/空串原样返回 ``None``。"""
    if value is None:
        return None
    if not isinstance(value, str):
        raise InvalidMobileError(f"mobile must be str or None, got {type(value)!r}")
    cleaned = _SEPARATORS.sub("", value.strip())
    if not cleaned:
        return None
    if cleaned.startswith("00"):
        cleaned = "+" + cleaned[2:]
    if not cleaned.startswith("+"):
        if not cleaned.isdigit():
            raise InvalidMobileError(f"not a phone number: {value!r}")
        if len(cleaned) == 11 and cleaned.startswith("1"):
            cleaned = "+" + default_country_code + cleaned
        else:
            raise InvalidMobileError(
                f"ambiguous national number without country code: {value!r}"
            )
    if not is_e164(cleaned):
        raise InvalidMobileError(f"not a valid E.164 number: {value!r}")
    return cleaned
