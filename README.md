# Military Transit Camp Management System

> Standalone, offline-capable desktop application for managing soldier transit records with QR-based identification.

---

## Overview

This system replaces manual register-based tracking at military transit camps. When a soldier first registers, a unique ID and QR code are generated. On subsequent visits, scanning the QR instantly retrieves their full history.

### Key Features

| Feature | Description |
|---|---|
| **Soldier Registration** | Capture all personal and visit details, auto-generate unique System ID |
| **QR Code Generation** | Printable QR labels with soldier info, sent to Windows printer automatically |
| **Label Scanning** | USB barcode reader for instant record retrieval with back/reset controls |
| **Windows Print** | Barcode and ID only (no personal details) sent directly to the Windows print dialog on registration and on demand |
| **Visit Tracking** | Full history of all visits per soldier, with **Mark as Left** for departures |
| **Date & Time Pickers** | Calendar dropdown for dates, 24-hour box for times (type `0800` or `08:00`) |
| **Auto Stay Duration** | Duration between reporting and dispatch dates calculated automatically |
| **Search** | Search by Army No, Name, System ID, Rank, or Formation |
| **Export** | CSV, Excel, and ZIP bundle export of all data |
| **Admin Panel** | User management, audit logs, data export |
| **Backup & Restore** | One-click backup; every backup is checked before it is saved or restored |
| **Security** | Role-based access, password hashing (PBKDF2), field-level encryption (Fernet) |
| **Offline Operation** | Works completely offline after initial setup |

---

## Quick Start

> **New to this?** Read `INSTALL.txt`- it has the simplest step-by-step instructions.

### Prerequisites

- **Windows 10/11** (primary target)
- **Python 3.10+**- [Download here](https://www.python.org/downloads/)
  -  During installation, check **"Add Python to PATH"**
- **Internet access** (for initial setup only- the app works fully offline afterward)
- **USB barcode reader** (optional, keyboard type, e.g. Symbol LS2208- you can always type IDs manually)
- **Printer** (optional, for QR label printing)

### Installation  (one time only)

1. **Extract** the ZIP file to any folder (e.g., `C:\TransitCamp\`)
2. **Double-click** `setup.bat`
3. Wait for dependencies to install (~2-5 minutes)
4. **Done!**  You do NOT need internet again after this step.

### Running the Application

1. **Double-click** `run.bat`
2. Login with default credentials:
   - **Username:** `admin`
   - **Password:** `admin@123`
3. ⚠ **Choose a new password** when asked. Write it down: it cannot be recovered

---

## Tech Stack

| Component | Technology | Justification |
|---|---|---|
| **Language** | Python 3.10+ | Single language for all layers, huge ecosystem, easy packaging |
| **UI Framework** | CustomTkinter | Modern look, native feel, no browser dependency, lightweight |
| **Database** | SQLite (WAL mode) | Zero-config, file-based, perfect for single-machine offline use |
| **QR Generation** | `qrcode` + Pillow | Pure Python, generates high-quality PNG/labels |
| **Barcodes** | `python-barcode` (Code 128) | Pure Python, standard library for 1D barcodes |
| **Label Scanning** | USB barcode reader | Types like a keyboard, so no driver or library is needed |
| **Encryption** | `cryptography` (Fernet) | AES-128-CBC encryption for sensitive fields at rest |
| **Password Hashing** | PBKDF2-SHA256 (260k iterations) | Industry-standard, no C dependency |
| **Export** | `openpyxl` | Excel export with formatting, also CSV via stdlib |
| **Packaging** | PyInstaller | Creates standalone .exe, no Python needed on target |

---

## Project Structure

```
Recruitment_App_Project/
├── INSTALL.txt                # ★ READ THIS FIRST- 3-step install guide
├── setup.bat                  # One-click setup (installs dependencies)
├── run.bat                    # Launch the application
├── build.bat                  # Build standalone .exe (advanced)
├── build_zip.py               # Create distributable ZIP (advanced)
├── requirements.txt           # Python dependencies
├── README.md                  # This file
├── TROUBLESHOOTING.md         # Common issues & fixes
│
├── app/
│   ├── main.py                # Entry point
│   ├── config.py              # All configuration, colors, constants
│   │
│   ├── database/
│   │   ├── schema.py          # SQL schema definition
│   │   ├── db_manager.py      # CRUD operations, encryption, thread safety
│   │   └── backup.py          # Backup / restore logic
│   │
│   ├── services/
│   │   ├── auth_service.py    # Login, user management, RBAC
│   │   ├── soldier_service.py # Business logic orchestration
│   │   ├── qr_service.py      # QR generation, label creation, scanning
│   │   └── export_service.py  # CSV / Excel / ZIP export
│   │
│   ├── ui/
│   │   ├── app_window.py      # Main window, sidebar, navigation history
│   │   ├── login_frame.py     # Login screen
│   │   ├── dashboard_frame.py # Dashboard with stats & quick actions
│   │   ├── register_frame.py  # Soldier registration (date/time pickers)
│   │   ├── scan_frame.py      # Barcode reader / manual ID lookup
│   │   ├── search_frame.py    # Search with results table + ZIP export
│   │   ├── soldier_detail_frame.py  # Soldier details + visit history
│   │   ├── admin_frame.py     # User mgmt, logs, export
│   │   ├── backup_frame.py    # Backup, restore & data export
│   │   └── components/
│   │       ├── styled_widgets.py    # Reusable UI (pop-ups, DatePicker…)
│   │       └── qr_print_dialog.py   # QR print preview + Windows print
│   │
│   └── utils/
│       ├── encryption.py      # Fernet encryption + password hashing
│       ├── validators.py      # Input validation
│       └── helpers.py         # Date/time, file helpers
│
├── data/                      # Created at runtime
│   ├── transit_camp.db        # SQLite database
│   ├── .keyfile               # Encryption key (hidden)
│   ├── backups/               # Backup ZIP files
│   ├── qr_codes/              # Generated QR images
│   └── exports/               # Exported CSV / Excel / ZIP files
│
└── docs/
    ├── PACKAGING.md            # How to build distributable ZIP
    └── TESTING_CHECKLIST.md    # Manual testing checklist
```

---

## Database Schema

### `soldiers`- Master record per soldier
| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK | Auto-increment |
| system_id | TEXT UNIQUE | e.g., `TC-202603-00001` |
| army_no | TEXT | **Encrypted** |
| rank | TEXT | |
| name | TEXT | **Encrypted** |
| fmn | TEXT | Formation |
| identity_card_no | TEXT | **Encrypted** |
| mobile_no | TEXT | **Encrypted** |
| qr_code_path | TEXT | Path to label PNG |
| created_at | TEXT | ISO timestamp |
| updated_at | TEXT | ISO timestamp |
| created_by | INTEGER FK | → users.id |

### `visits`- One row per transit camp visit
| Column | Type |
|---|---|
| id | INTEGER PK |
| soldier_id | INTEGER FK → soldiers.id |
| reporting_date | TEXT (DD-MM-YYYY) |
| reporting_time | TEXT (HH:MM) |
| despatch_date | TEXT |
| despatch_time | TEXT |
| stay_duration | TEXT |
| mode_of_dispatch | TEXT |
| bed_no | TEXT |
| remark | TEXT |
| created_at | TEXT |
| created_by | INTEGER FK |

### `users`- System users
| Column | Type |
|---|---|
| id | INTEGER PK |
| username | TEXT UNIQUE |
| password_hash | TEXT (PBKDF2) |
| role | TEXT (`admin` / `operator`) |
| is_active | INTEGER |
| created_at | TEXT |
| last_login | TEXT |

### `audit_log`- All significant actions
| Column | Type |
|---|---|
| id | INTEGER PK |
| user_id | INTEGER FK |
| username | TEXT |
| action | TEXT |
| details | TEXT |
| timestamp | TEXT |

---

## Security

| Layer | Implementation |
|---|---|
| **Authentication** | Username/password login required |
| **Password Storage** | PBKDF2-SHA256 with 260,000 iterations + random salt |
| **Role-Based Access** | Admin (full access) / Operator (no export, backup or user management) |
| **Data Encryption** | Sensitive fields (Army No, Name, ID Card, Mobile) encrypted with Fernet (AES-128-CBC) |
| **Key Storage** | Encryption key in hidden `.keyfile`, separate from database |
| **Audit Trail** | All actions logged with user, timestamp, and details |
| **Export Control** | Only admin role can export data |

---

## Usage Guide

### Registering a New Soldier
1. Click **Register** in sidebar
2. Fill in personal details (Army No, Rank, Name, etc.)
3. Pick dates using the **calendar dropdown** (click the 📅 button)
4. Type times in 24-hour form: `0800` or `08:00`
5. **Stay duration is calculated automatically** when both dates are set
6. Click **Register & Generate QR**
7. The **Windows print dialog** opens automatically so you can print the barcode (code and ID only)
8. A preview dialog also appears with options to Open File / Open Folder

### Scanning a Label
1. Plug in the USB barcode reader
2. Click **Scan Label** in sidebar
3. Scan the **striped barcode** on the printed label (1D readers cannot read the QR code)
4. The soldier's info appears automatically
5. Choose an action:
   - **View Details**- open the full soldier record
   - **Print Code**- print the barcode and ID only
   - **Scan Again**- reset and scan the next label
6. Press **← Back** to return to the previous page (or reset if results are showing)

### Manual Lookup
- Go to **Scan Label** → type the System ID → press Enter or click Look Up
- Or go to **Search** → search by Army No, Name, etc.

### Exporting Data
- **Search page** → click ** Export ZIP** to bundle current results
- **Backup page** → click **Export All (ZIP)** or **Export Excel** for full data export
- **Admin Panel** → export CSV or Excel for soldiers / visits

### Backup & Restore
1. Go to **Backup** in sidebar
2. Click **Create Backup Now**
3. Backup ZIP is saved to `data/backups/`
4. Copy ZIP to external drive for safekeeping
5. To restore: select a backup from the list and click **Restore**, then log in again

A backup ZIP holds the records *and* the key that opens them, so keep the drive locked away.
The data that was replaced stays in `data/` as `*.before_restore`.

### When a Soldier Leaves
Open the soldier, then click **Mark as Left** on the visit. Use **Edit** to correct a visit.
If a returning soldier is registered again, the app offers to open their existing record.

### Creating the Distributable ZIP
To share this application with others:
1. Open a command prompt in the project folder
2. Run: `python build_zip.py`
3. Share the resulting `TransitCampManager_v1.0.zip`
4. The recipient follows the 3 steps in `INSTALL.txt`

---

## Tests
From the project folder: `venv\Scripts\python -m unittest`

The tests use a temporary data folder and never touch your records.

---

## License

Internal use only – Military Transit Camp Management.
