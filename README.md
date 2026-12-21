# Military Transit Camp Management System

> Standalone, offline-capable desktop application for managing soldier transit records with QR-based identification.

---

## Overview

This app replaces the paper register at a transit camp. It shows who is in camp, records arrivals and departures, suggests a bed, and makes the daily report. Each soldier gets a printed label, so the next visit starts with one scan.

### Key Features

| Feature | Description |
|---|---|
| **In camp now** | The home screen: who is here, their bed, and who is due or overdue. Sort, filter and print it |
| **One box for scan or Army No** | Opens the right screen: their page, a new arrival, or registration |
| **Mark left** | One click, with Undo |
| **Beds** | The app suggests the first free bed that suits the rank. You can always pick or type another |
| **Buildings** | An admin sets the buildings, number of beds and who they are for |
| **Daily report** | Overview on one page, or Detailed with every name. Saved as PDF, ready to print |
| **Labels** | Barcode and ID only, no personal details, sent to the Windows print window |
| **Search** | By name, Army No, rank, unit or mobile, with everyone's full visit history |
| **Backup** | Made every day by itself. Reminds an admin to copy one to a USB drive |
| **Indoor and Outdoor view** | Soft light colours for indoors, strong contrast for sunlight |
| **Security** | Logins, admin and operator roles, passwords stored safely, personal details encrypted |
| **Offline** | No internet needed after setup |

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
│   │   ├── soldier_service.py # Arrivals, departures, beds, buildings
│   │   ├── qr_service.py      # Labels
│   │   ├── report_service.py  # Daily report and in-camp list as PDF pages
│   │   └── export_service.py  # CSV / Excel / ZIP export
│   │
│   ├── ui/
│   │   ├── app_window.py      # Main window, top menu, messages
│   │   ├── login_frame.py     # Login screen
│   │   ├── in_camp_frame.py   # Home: who is in camp, scan box
│   │   ├── arrival_frame.py   # Someone who has been here before
│   │   ├── register_frame.py  # Someone new
│   │   ├── search_frame.py    # Everyone who was ever here
│   │   ├── report_frame.py    # Daily report
│   │   ├── soldier_detail_frame.py  # One soldier: details and visits
│   │   ├── admin_frame.py     # Users, beds, activity, export
│   │   ├── backup_frame.py    # Backup, restore, copy to USB
│   │   └── components/
│   │       ├── styled_widgets.py    # Lists, pop-ups, buttons, date box
│   │       ├── forms.py             # Details, visit and building forms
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
│   ├── qr_codes/              # Label images
│   ├── reports/               # Daily report and in-camp PDFs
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
| bed_no | TEXT, e.g. `Barrack A-7` |
| remark | TEXT |
| expected_date | TEXT (DD-MM-YYYY), blank if not known |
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

### `settings`- Choices kept by the app
| Column | Type |
|---|---|
| key | TEXT PK, e.g. `buildings` |
| value | TEXT |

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

### Someone arrives
1. On **In camp**, scan the label or type the Army No, then press Enter
2. Been here before: check the details, then click **Save arrival**
3. New: the **Register** screen opens with the Army No filled in. Add the name, rank and mobile, then click **Register**
4. Today's date, the time and a free bed are already filled in. Change any of them if needed

Scan the **striped barcode** on the printed label. Laser readers cannot read the square QR code.

### Someone leaves
Click **Mark left** on their row. Clicked the wrong one? **Undo** is at the bottom of the window.
**Change time or travel** is next to it, for the exact time or how they travelled.

**Expected to leave** is only a plan. It shows who is due or overdue, and nobody is marked as left by it.

### Finding people in a long list
- Click a column heading to sort. Click again to reverse it, and once more for the usual order
- Use **Show** to see only some people: overdue, due today, no bed, one rank group or one building
- Lists longer than 50 have **Next page** at the bottom
- **Print this list** prints the people you are looking at, on every page, in the same order

### Beds and buildings
Admin: **Admin**, then **Beds**. Add, edit, move up or remove buildings. The top one fills up first.
The app comes with an example camp: Barrack A and B with 30 beds, and 10 each for JCOs and Officers.
A tent or a shared bed is fine too: choose **Other**, or pick a bed that is taken. The app tells you, but does not stop you.

### Daily report
Open **Daily report** and pick a day.
- **Overview**: strength, beds and overdue people on one page
- **Detailed**: the same, then everyone who arrived, left or stayed

**Open to print or save** makes a PDF in `data/reports/`. These PDFs are not locked, so keep them safe.

### Backup and restore
- The app makes a backup every day it is opened and keeps the last 30. Your own backups are never removed
- On **Backup**, use **Copy to a USB drive** once a week. The app reminds you
- To restore, pick a backup from the list and click **Restore**, then log in again

A backup holds the records *and* the key that opens them, so keep the drive locked away.
The data that was replaced stays in `data/` as `*.before_restore`.

### Exporting data
Admin: **Admin**, then **Export**, for everyone. Or **Search**, then **Export these**, for the people found.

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
