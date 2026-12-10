"""nova-gui 渲染层（需安装 ``nova-gui[gui]``）。

本包刻意不从 ``nova_gui/__init__.py`` 重导出：无 Qt 环境只装基础包也能跑门禁。
"""
from __future__ import annotations

from .app import QML_PATH, GuiBootError, launch_gui
from .viewmodel import CddViewModel

__all__ = ["CddViewModel", "GuiBootError", "QML_PATH", "launch_gui"]
