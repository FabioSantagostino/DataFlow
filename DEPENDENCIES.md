# DataFlow v1.0.0 — Dependency and redistribution review

## Source publication

The [MIT license](LICENSE) applies to DataFlow material the author can license. Dependencies and third-party assets retain their own terms. The source distribution excludes installed packages and executable builds.

`requirements.txt` installs runtime packages. `requirements-dev.txt` includes runtime packages and pytest. `requirements-build.txt` adds PyInstaller. NumPy is installed through pandas. The versions below record a tested Windows environment. These files are not a complete lockfile.

## Windows validation build

Python 3.12.10, pandas 2.2.3, NumPy 2.5.5, openpyxl 3.1.5, PySide6 and Shiboken 6.12.1, pytest 9.2.0 and PyInstaller 6.22.3 form the local reference environment. The requirements files allow some versions to vary. Recheck resolved versions and actual binaries after rebuilding.

PyInstaller's QtGui hook collects platform input context plugins. The RC1 plugin `qtvirtualkeyboardplugin.dll` imports `Qt6VirtualKeyboard.dll`. DataFlow uses standard Qt widgets and does not request the Qt Virtual Keyboard input method. The Windows specification filters these two native files. The build script checks for remaining Virtual Keyboard filenames. This exclusion provides no license clearance.

## Executable redistribution remains blocked

Before sharing any executable, complete and record the following checks for the exact build.

1. Inventory all shipped files, including the Python runtime, NumPy native libraries, pandas, openpyxl, PySide6, Shiboken, Qt plugins, Qt PDF, QML, Quick, platform runtimes and PyInstaller bootloader. Identify any components requiring separate terms or removal.
2. Check the applicable licenses and distribution rights for each version, including native dependencies and assets. Review [Qt licensing](https://doc.qt.io/qt-6/licensing.html), [Qt for Python](https://doc.qt.io/qtforpython-6/commercial/index.html) and [PyInstaller licensing](https://pyinstaller.org/en/stable/license.html). No commercial license is assumed.
3. Assemble applicable license texts, copyright notices, attribution and corresponding source or offer arrangements. Review [Qt LGPL guidance](https://www.qt.io/development/open-source-lgpl-obligations), including library replacement, relinking and debugging rights where applicable. Verify the proposed distribution terms and technical setup with a qualified reviewer.
4. Test the complete folder on a clean Windows machine without Python, including import, editing, export, startup and shutdown. Record the final audit and approval separately.

`packaging/collect_notices.py` copies available metadata and notices into `third_party_review`. It includes development packages and may miss native components and license texts. The RC2 review found only commercial reference files in PySide6 notice directories. Neither an inventory nor an accessible onedir layout proves compliance.
