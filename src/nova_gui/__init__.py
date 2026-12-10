"""nova-gui —— PySide6 桌面端与 CDD 约束驱动内核。

版本唯一真相源：`nova_gui.__about__.__version__`；
`pyproject.toml` 通过 `dynamic = ["version"]` 派生，禁止静态双写（坑位 99）。
"""
from __future__ import annotations

from .__about__ import __version__

__all__ = ["__version__"]
