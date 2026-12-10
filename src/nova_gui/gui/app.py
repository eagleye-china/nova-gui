"""QML 启动器：把 CDD 视图模型注入根窗口并加载渲染层（法源 §6 S5）。

仅在 ``--gui`` 模式或被显式导入时加载 PySide6；CLI 与无 GUI CI 不碰 Qt。
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlApplicationEngine

from .viewmodel import CddViewModel

QML_PATH = Path(__file__).resolve().parents[1] / "qml" / "main.qml"


class GuiBootError(RuntimeError):
    """QML 文件缺失或根对象创建失败。"""


def launch_gui(
    table_path: str | Path,
    instance_path: str | Path,
    *,
    component_version: str = "1.0.0",
    threshold: float = 0.85,
    smoke_ms: int = 0,
) -> int:
    """启动 GUI；``smoke_ms>0`` 时定时退出，供 offscreen CI 冒烟。"""
    if not QML_PATH.is_file():
        raise GuiBootError(f"QML 入口缺失：{QML_PATH}")

    app = QGuiApplication.instance() or QGuiApplication([])
    engine = QQmlApplicationEngine()
    view_model = CddViewModel(
        table_path,
        instance_path,
        component_version=component_version,
        threshold=threshold,
    )
    # 先让根对象创建出声明的 vm 属性，再注入实例；qmllint 因此能静态解析 vm。
    engine.load(QUrl.fromLocalFile(str(QML_PATH)))
    roots = engine.rootObjects()
    if not roots:
        raise GuiBootError(f"QML 根对象创建失败：{QML_PATH}")
    roots[0].setProperty("vm", view_model)
    view_model.load(str(table_path), str(instance_path))

    if smoke_ms > 0:
        QTimer.singleShot(smoke_ms, app.quit)
    return int(app.exec())


__all__ = ["GuiBootError", "QML_PATH", "launch_gui"]
