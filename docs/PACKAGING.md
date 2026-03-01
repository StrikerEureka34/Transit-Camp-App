# Packaging Instructions

## How to Build a Distributable ZIP

This document explains how to create a distributable package that can be shared with other users.

---

## Option A: Automated ZIP Build (Recommended)

Use the included `build_zip.py` script to create a clean distributable ZIP automatically.

### Steps:

1. Open a command prompt in the project folder
2. Run:
   ```
   python build_zip.py
   ```
3. Output: `TransitCampManager_v1.0.zip` in the project root

The script automatically:
- Includes all source code, docs, batch scripts, and `INSTALL.txt`
- Excludes `venv/`, `data/`, `__pycache__/`, `.git/`, build artifacts
- Creates empty `data/` subdirectory structure inside the ZIP
- Shows a summary of files included and ZIP size

### What the ZIP contains:
```
TransitCampManager/
  ├── INSTALL.txt           ★ Simple 3-step guide for novices
  ├── setup.bat             ★ One-click dependency installation
  ├── run.bat               ★ Launch the application
  ├── README.md
  ├── TROUBLESHOOTING.md
  ├── requirements.txt
  ├── build.bat
  ├── build_zip.py
  ├── app/                  (all source code)
  ├── docs/                 (documentation)
  └── data/                 (empty directory structure)
```

### User instructions (share these):
1. Extract the ZIP to any folder
2. Read `INSTALL.txt`
3. Double-click `setup.bat` (needs internet, one time only)
4. Double-click `run.bat`

---

## Option B: Standalone Executable (No Python Required)

Uses PyInstaller to create a self-contained `.exe`.

### Prerequisites:
- Complete setup via `setup.bat` first
- PyInstaller: `pip install pyinstaller`

### Steps:

1. **Run the build script:**
   ```
   build.bat
   ```

2. **Output:** `dist\TransitCampManager\`
   - Contains `TransitCampManager.exe` and all dependencies
   - Create `data\` subfolders inside if needed

3. **Create ZIP:**
   - Navigate to `dist\`
   - Zip the entire `TransitCampManager\` folder
   - Name it: `TransitCampManager_Standalone_v1.0.zip`

4. **User instructions:**
   1. Extract ZIP
   2. Run `TransitCampManager.exe`
   3. No Python or internet required!

### Troubleshooting Build Issues:

- **Anti-virus blocks .exe:** Add exception for build folder
- **Missing DLLs:** Ensure build is run from the same machine type as target
- **Large file size (~200MB):** Normal for PyInstaller bundles
- **customtkinter assets missing:** The `--collect-all customtkinter` flag handles this

---

## Option C: Using `zipapp` (Single Python Zipapp)

A lighter alternative if Python is available on target:

```bash
python -m zipapp app --main app.main:main --output TransitCamp.pyz
```

Users run: `python TransitCamp.pyz`

---

## Distribution Checklist

- [ ] Default admin password unchanged (user changes on first login)
- [ ] No sensitive data in the package (empty `data/` folder)
- [ ] README.md included
- [ ] TROUBLESHOOTING.md included
- [ ] setup.bat tested on a clean Windows machine
- [ ] Test the application end-to-end before packaging
