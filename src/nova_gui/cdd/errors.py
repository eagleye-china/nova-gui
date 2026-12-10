"""CDD 异常族。

法源：`docs/生成式UI-企业级旗舰版落地实施方案.md` §2 / §3 / §5。
全部继承 :class:`CDDError`，便于门禁与调用方一网打尽。
"""
from __future__ import annotations


class CDDError(Exception):
    """CDD 基类。"""


class SchemaError(CDDError):
    """条件表结构 / 字段 / 权重不合法（阻断级）。"""


class UndecidableError(CDDError):
    """可判定率低于阈值（阻断级）。"""


class ConstraintConflict(CDDError):  # noqa: N818 - 法源 §3.2 锚点名，不改
    """必守条件互斥；引擎不自动修复，须人工裁决。"""


class StateAuditError(CDDError):
    """越界写入或假零值（阻断级）。"""
