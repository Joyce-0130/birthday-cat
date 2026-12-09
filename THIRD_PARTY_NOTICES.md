# Third-party notices

This personal desktop app includes Python, PySide6 / Qt for Python, and the PyInstaller bootloader. The companion source package includes the application's Python source and build script. The user's supplied artwork remains their artwork.

- Python: Python Software Foundation License. https://www.python.org/psf/license/
- PySide6 / Qt: distributed under the LGPL v3 option. The dynamically linked Qt libraries remain replaceable in `Windows/CatCompanion/_internal`. https://www.qt.io/licensing/open-source-lgpl-obligations
- Qt / PySide6 corresponding source releases: https://download.qt.io/official_releases/QtForPython/pyside6/PySide6-6.8.3-src/ and https://download.qt.io/archive/qt/6.8/6.8.3/submodules/
- PyInstaller: GPL v2 or later with the bootloader exception permitting distribution of bundled applications. https://pyinstaller.org/en/stable/license.html
- Open-Meteo weather data: CC BY 4.0. https://open-meteo.com/ ; geocoding names from GeoNames. https://www.geonames.org/

Copies of the installed dependency license texts are in `licenses/`. No weather data is bundled. Network requests occur when the user requests a weather lookup.
