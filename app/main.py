import argparse
import pathlib
import sys

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QFont, QGuiApplication
from PySide6.QtWidgets import QApplication

from . import config
from .engine import CaptionEngine
from .ui import ControlPanel, SubtitleOverlay


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--demo", nargs="?", const="demo", default=None, help="用示例音频演示（不采集实时声音）")
    ap.add_argument("--auto", action="store_true", help="启动后自动开始")
    ap.add_argument("--seconds", type=float, default=0, help="运行若干秒后自动退出（调试用）")
    ap.add_argument("--shot", default="", help="退出前把窗口截图保存到目录（调试用）")
    args = ap.parse_args()

    demo_wav = None
    if args.demo:
        p = pathlib.Path(args.demo)
        if args.demo == "demo":
            p = config.ROOT / "assets" / "demo_ja.wav"
        demo_wav = p if p.exists() else None

    app = QApplication(sys.argv)
    app.setFont(QFont("Microsoft YaHei UI", 9))
    app.setQuitOnLastWindowClosed(False)

    engine = CaptionEngine(demo_wav=demo_wav)
    overlay = SubtitleOverlay(on_quit=app.quit)
    control = ControlPanel(engine, overlay, on_quit=app.quit)

    def show_control():
        control.show()
        control.raise_()
        control.activateWindow()

    overlay._on_show_control = show_control

    overlay.show()
    control.show()

    if args.auto or args.demo:
        QTimer.singleShot(600, control._start)

    if args.seconds > 0:
        QTimer.singleShot(int(args.seconds * 1000), lambda: _finish(app, engine, control, overlay, args.shot))

    rc = app.exec()
    try:
        engine.shutdown()
    except Exception:
        pass
    sys.exit(rc)


def _finish(app, engine, control, overlay, shot_dir):
    if shot_dir:
        d = pathlib.Path(shot_dir)
        d.mkdir(parents=True, exist_ok=True)
        overlay.grab().save(str(d / "overlay.png"))
        control.grab().save(str(d / "control.png"))
        screen = QGuiApplication.primaryScreen()
        if screen is not None:
            screen.grabWindow(0).save(str(d / "screen.png"))
    app.quit()


if __name__ == "__main__":
    main()
