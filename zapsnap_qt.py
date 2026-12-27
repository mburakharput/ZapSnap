"""Default PySide6 (Qt) entry point for ZapSnap."""


def main(argv=None):
    try:
        from src.ui.qt_app import main as qt_main
    except ImportError as exc:
        if exc.name and (exc.name == 'PySide6' or exc.name.startswith('PySide6.')):
            raise SystemExit('PySide6 yüklü değil: python -m pip install -r requirements-qt.txt') from exc
        raise
    return qt_main(argv)


if __name__ == '__main__':
    raise SystemExit(main())
