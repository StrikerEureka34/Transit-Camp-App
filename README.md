# Transit Camp

A Windows app that replaces the paper register at a military transit camp. It shows who is in camp, records arrivals and departures, suggests a bed and makes the daily report. It works without internet.

![The In camp screen](docs/guide/home.png)

## Use the app

1. Get `TransitCamp_v1.1.0.zip` and extract it.
2. Open the **Transit Camp** folder and double-click **Transit Camp**.
3. Choose a password. Your username is `admin`.

You need Windows 10 or 11 (64-bit). There is nothing to install.

The [user guide](docs/User%20guide.pdf) explains every task with pictures, from adding a soldier to taking a backup. In the app, click **Help** or press F1 to open it.

## What it does

- Lists everyone in camp, with their bed and when they should leave. You can sort, filter and print the list.
- Takes a scanned label or an Army No in one box and opens the right screen.
- Marks someone as left with one click, and can undo it.
- Fills in the date, the time and a free bed that suits the rank. You can change any of them.
- Makes a daily report as a PDF: a one-page overview, or a detailed one with every name.
- Backs up every day, and reminds an admin once a week to copy a backup to a USB drive.
- Has soft colours for indoors and strong ones for sunlight.

A USB barcode scanner is optional. It needs no driver. The app was made with the Symbol LS2208 in mind, which reads the striped barcode but not the square QR code.

## Keep the records safe

All records are in the `data` folder next to the app. Names, Army Nos, mobile and identity card numbers are encrypted there, and the key is in the same folder, in the hidden file `.keyfile`. So anyone who has the whole folder, or a backup, can read the records.

Printed reports, PDFs and Excel exports are not encrypted.

Never put the `data` folder, a backup or an export on GitHub.

## Work on the code

You need Python 3.10 or newer, and internet for the first setup.

| To do this | Run this |
|---|---|
| Set up | `setup.bat` |
| Start the app | `run.bat` |
| Run the tests | `venv\Scripts\python -m unittest` |
| Add five demo people | `venv\Scripts\python demo_data.py` |
| Remove them again | `venv\Scripts\python demo_data.py remove` |
| Make the ZIP to hand over | `venv\Scripts\python build_zip.py` ([more](docs/PACKAGING.md)) |
| Make the user guide again | `venv\Scripts\python docs/guide/make_guide.py` |

The tests use a temporary folder and never touch real records.

### Where things are

| Folder | What is in it |
|---|---|
| `app/ui` | The screens. `app_window.py` is the main window, `in_camp_frame.py` the first screen |
| `app/services` | The rules: arrivals, beds, reports, labels, logins, exports |
| `app/database` | The tables, reading and writing records, backups |
| `app/utils` | Encryption, checking what was typed, dates |
| `docs` | User guide, packaging and the testing checklist |
| `tests` | Automatic tests |

It is written in Python with CustomTkinter for the screens and SQLite for the records. Labels use `python-barcode` and `qrcode`, and PyInstaller makes the finished program.

### Tables

| Table | One row for each |
|---|---|
| `soldiers` | soldier, with a number such as `TC-202612-00001` |
| `visits` | stay in camp: arrival, departure, bed, expected date and remark. Someone is in camp while `despatch_date` is empty |
| `users` | person who can log in, as `admin` or `operator` |
| `audit_log` | action, with who did it and when |
| `settings` | choice the app remembers, such as the buildings |

The full list of columns is in [schema.py](app/database/schema.py).

## More

- [Troubleshooting](TROUBLESHOOTING.md)
- [Testing checklist](docs/TESTING_CHECKLIST.md)
- [Licence](LICENSE.md)
