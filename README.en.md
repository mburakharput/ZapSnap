<p align="center">
  <img src="assets/zapsnap-256.png" alt="ZapSnap Logo" width="96" height="96" />
</p>

<h1 align="center">ZapSnap</h1>

<p align="center">
  <strong>A Windows tool for editing TV channel lists, smart classification, filtering, and importing supported device formats.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.12%2B-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12+" />
  <img src="https://img.shields.io/badge/Security-Ed25519%20%2B%20SHA256-16A34A?style=for-the-badge" alt="Ed25519 Signed" />
  <img src="https://img.shields.io/badge/Platform-Windows-0078D6?style=for-the-badge&logo=windows&logoColor=white" alt="Windows" />
  <img src="https://img.shields.io/badge/License-MIT-indigo?style=for-the-badge" alt="MIT License" />
</p>

<p align="center">
  <a href="README.md"><img src="https://img.shields.io/badge/Dil-Türkçe-E30A17?style=for-the-badge" alt="Türkçe" /></a>
  <a href="README.en.md"><img src="https://img.shields.io/badge/Language-English-2563EB?style=for-the-badge" alt="English" /></a>
</p>

---

## Key Features

- **Channel List Editing & Drag-and-Drop:** Fast sorting, filtering, bulk selection, and editing on working copies (`tkinterdnd2`).
- **Automatic Channel Classification:** Türksat 42°E records and priority rules for channel categorization and country review ([CLASSIFICATION.md](CLASSIFICATION.md)).
- **Multi-Device Format Import:** Reads Dreamstar and other supported TV/satellite receiver channel list formats ([DESTEKLENEN-BICIMLER.md](DESTEKLENEN-BICIMLER.md)).
- **Device Safety:** Works only on working copies; never modifies original device backups.
- **Signed Update Verification:** Secure version checks with Ed25519 public keys and SHA-256 integrity; updates are rejected on signature or integrity failure.

---

## Install & Run

```powershell
git clone https://github.com/mburakharput/ZapSnap.git
cd ZapSnap
python -m pip install -r requirements.txt
python zapsnap_app.py
```

### Building the Windows Application

```powershell
.\build-windows.ps1 -Version 0.5.10
```

`build-windows.ps1` runs the tests, then builds with PyInstaller and updates the version metadata. `-Version` must be in `X.Y.Z` or `X.Y.Z.W` form.

### Tests

```powershell
python -m unittest discover -s tests -v
```

Tests live under `tests/` (`unit`, `devices`, `ui`, `security`, `packaging`). When real device samples are not present under `format-research/upstream/source`, device tests are skipped; this does not cause failures in a normal run.

---

## Project Structure

```text
ZapSnap/
|-- zapsnap_app.py                        # Application entry point (stays at root)
|-- zapsnap_legacy_v04.py                 # Legacy v04 editor (backward compatibility)
|-- zapsnap_real_fixture_regression.py    # Real-device regression runner
|-- src/
|   |-- channels/                         # Channel analysis and tools
|   |-- devices/                          # Device import and format readers
|   |-- favorites/                        # Favorite merging and synthesis
|   |-- storage/                          # Preferences, data migration, and locks
|   |-- recovery/                         # Recovery and history records
|   |-- updates/                          # Signed updater and configuration
|   |-- ui/                               # Theme, layout, columns, and workspace
|-- tests/
|   |-- unit/  devices/  ui/  security/  packaging/
|-- data/                                 # Pinned test and regression fixtures
|-- packaging/                            # Build, installer, and test tools
|-- assets/                               # Logos, icons, and source graphics
|-- build-windows.ps1                     # Windows build and test script
|-- ZapSnap.spec                          # PyInstaller definition
|-- requirements.txt / requirements-build.txt
```

---

## Download

Ready Windows builds are published in the [Software Releases](https://github.com/mburakharput/Software-Releases) repository.

---

## License

This project is licensed under the [MIT License](LICENSE).
### PySide6 preview — rebased on latest source

The optional Qt preview is integrated with the uploaded latest ZapSnap sources and now includes field-aware search, category/favorite filters, confirmed bulk edits and sorting, and a read-only local satellite frequency table. The default Windows build still uses Tk. See [migration details (Turkish)](docs/QT-GECIS-ASAMA-1.md).

### Stage 17 — Safe session recovery

Run the optional Qt preview using `Başlat.bat` on Windows. Recovery stores
unsaved channels and bounded undo/redo history separately from legacy Tk data.
Exporting over the active source file is refused. See [stage 17 notes (Turkish)](QT-Gecis-Asama17.md).
The default packaged build remains Tk until Windows Qt acceptance testing is complete.

### Stage 18 — Panasonic SVL and device inspection

Read-only support for two verified Panasonic DVB-S/C SVL exports.
The Qt Device Formats page now includes file compatibility inspection with an
optional channel-name preview. See [format scope and checks](docs/PANASONIC-SVL.md).
