from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from ui.main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    app.setApplicationName(
        "Quotex Vision AI"
    )

    app.setApplicationDisplayName(
        "Quotex Vision AI — 1900×850 Live Reader"
    )

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(
        main()
    )
