"""
Build a distributable ZIP of the Transit Camp Management System.

Run:  python build_zip.py
Output: TransitCampManager_v1.0.zip  (in project root)

The ZIP contains everything a novice needs:
  - Source code (app/)
  - Docs (docs/, README.md, TROUBLESHOOTING.md, INSTALL.txt)
  - Batch scripts (setup.bat, run.bat, build.bat)
  - requirements.txt

It excludes runtime/dev artifacts:
  - venv/, __pycache__/, data/, build/, dist/, .git/
"""

import os
import zipfile
import sys

VERSION = "1.0"
ZIP_NAME = f"TransitCampManager_v{VERSION}.zip"

# Directories & files to EXCLUDE from the ZIP
EXCLUDE_DIRS = {
    "venv",
    "__pycache__",
    ".pytest_cache",
    "tests",
    "data",
    "build",
    "dist",
    ".git",
    ".vscode",
    ".idea",
    "node_modules",
}

EXCLUDE_FILES = {
    ZIP_NAME,                  # don't include ourselves
    "build_zip.py",            # this script itself
    "demo_data.py",
    ".gitignore",
    ".env",
    "transit_camp.db",
    ".keyfile",
}

EXCLUDE_EXTENSIONS = {
    ".pyc",
    ".pyo",
    ".db",
    ".db-wal",
    ".db-shm",
}


def should_exclude(rel_path: str) -> bool:
    """Return True if the file should NOT go into the ZIP."""
    parts = rel_path.replace("\\", "/").split("/")

    # Exclude if any path component is in EXCLUDE_DIRS
    for part in parts:
        if part in EXCLUDE_DIRS:
            return True

    filename = parts[-1]

    # Exclude specific files
    if filename in EXCLUDE_FILES:
        return True

    # Exclude by extension
    _, ext = os.path.splitext(filename)
    if ext.lower() in EXCLUDE_EXTENSIONS:
        return True

    return False


def build_zip():
    project_root = os.path.dirname(os.path.abspath(__file__))
    zip_path = os.path.join(project_root, ZIP_NAME)

    # The top-level folder inside the ZIP
    archive_prefix = "TransitCampManager"

    file_count = 0

    print()
    print("=" * 60)
    print("  Building distributable ZIP")
    print("=" * 60)
    print()

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for dirpath, dirnames, filenames in os.walk(project_root):
            # Prune excluded directories so os.walk won't descend into them
            dirnames[:] = [d for d in dirnames if d not in EXCLUDE_DIRS]

            for fname in filenames:
                full_path = os.path.join(dirpath, fname)
                rel_path = os.path.relpath(full_path, project_root)

                if should_exclude(rel_path):
                    continue

                # Archive path with top-level folder prefix
                arc_name = os.path.join(archive_prefix, rel_path)
                zf.write(full_path, arc_name)
                file_count += 1

        # Also add empty data/ structure so the user doesn't need to create them
        for sub in ["data/", "data/backups/", "data/qr_codes/", "data/exports/"]:
            arc = os.path.join(archive_prefix, sub)
            zf.writestr(arc, "")  # empty directory marker

    size_mb = os.path.getsize(zip_path) / (1024 * 1024)

    print(f"  Files included : {file_count}")
    print(f"  Output         : {ZIP_NAME}")
    print(f"  Size           : {size_mb:.1f} MB")
    print()
    print("=" * 60)
    print("  ZIP created successfully!")
    print("=" * 60)
    print()
    print("  Share this file. The recipient should:")
    print("    1. Extract the ZIP")
    print("    2. Open the extracted folder")
    print("    3. Double-click  INSTALL.txt  (read first)")
    print("    4. Double-click  setup.bat")
    print("    5. Double-click  run.bat")
    print()

    return zip_path


if __name__ == "__main__":
    build_zip()
