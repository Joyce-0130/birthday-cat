"""Run with Python 3.10+ or build the included Windows executable."""
import argparse
import logging
import os
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Birthday Cat desktop companion")
    parser.add_argument("--smoke-test", action="store_true", help="Start briefly and exit, for build verification")
    parser.add_argument("--data-dir", help="Override the local data folder")
    args = parser.parse_args()
    if args.data_dir: os.environ["BIRTHDAYCAT_DATA_DIR"] = args.data_dir
    from PySide6.QtCore import QLocale, QLockFile, QTimer
    from PySide6.QtWidgets import QApplication, QMessageBox
    from catpet.storage import data_directory
    data = data_directory()
    logging.basicConfig(filename=str(data / "cat.log"), level=logging.WARNING,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    app = QApplication(sys.argv[:1]); app.setApplicationName("BirthdayCat")
    app.setOrganizationName("BirthdayCat"); app.setQuitOnLastWindowClosed(False)
    QLocale.setDefault(QLocale(QLocale.Language.Chinese, QLocale.Country.China))
    app.setStyle("Fusion")
    lock = QLockFile(str(data / "app.lock")); lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.information(None,"猫猫已经在啦","猫猫已经启动了。看看屏幕底边，或双击系统托盘里的猫猫图标。")
        return 0

    def exception_handler(kind, value, trace):
        logging.error("Unhandled error", exc_info=(kind,value,trace))
        QMessageBox.critical(None,"猫猫遇到一点问题","操作没有完成。详细记录已保存到本机数据文件夹的 cat.log。\n"+str(value))

    sys.excepthook = exception_handler
    try:
        from catpet.app import Companion
        companion = Companion(app, preview=args.smoke_test)
        app.aboutToQuit.connect(lock.unlock)
        if args.smoke_test: QTimer.singleShot(1600, companion.quit)
        return app.exec()
    except Exception:
        logging.exception("Startup failed")
        raise
    finally:
        lock.unlock()


if __name__ == "__main__":
    raise SystemExit(main())
