# Transit Camp

Soldiers arrive at a transit camp, stay a few nights and move on. Someone at the desk has to know who is here, which bed they have and when they leave.

This app does that job instead of the paper register. It runs on one Windows laptop and never needs the internet.

![The first screen: everyone in camp, with their bed and when they should leave](docs/guide/home.png)

## Find what you need

| I want to | Go to |
|---|---|
| Start using the app | [Get started](#get-started) |
| Learn how to do something, with pictures | [User guide (PDF)](docs/User%20guide.pdf) |
| See what the app can do | [What it does](#what-it-does) |
| Get a quick answer | [Common questions](#common-questions) |
| Fix a problem | [Troubleshooting](TROUBLESHOOTING.md) |
| Prepare the app for another laptop | [Making the ZIP](docs/PACKAGING.md) |
| Change the code | [For developers](#for-developers) |

## Get started

You need a laptop with Windows 10 or 11 (64-bit). There is nothing to install.

1. Copy `TransitCamp_v1.5.0.zip` to the laptop. Right-click it and choose **Extract All**.
2. Move the **Transit Camp** folder to the Desktop or Documents.
3. Open it and double-click **Transit Camp**, the green icon with a tent.
4. Choose a password. Your username is `admin`.

Write the password down and lock it away. Then set up your own buildings and beds: the app offers this the first time you log in.

The ZIP is not on this page. Ask whoever gave you the app, or [make it yourself](docs/PACKAGING.md).

## What it does

**When someone arrives**, click **Scan** and scan their label, or type their Army No. If they have been here before, Register opens filled in from their record. The date, the time and a free bed for their rank are filled in, and you can change any of them.

![Registering a new soldier](docs/guide/register.png)

**When someone leaves**, click **Mark left** on their row. If it was the wrong person, click **Undo**.

**For the Army software**, **To enter** lists each arrival and departure not typed into it yet, Down and Up apart. Click **Copy**, paste the Army No there, type the rest, then click **Entered**.

**During the day**, the first screen shows who is due to leave, who is overdue and who is booked to come. You can sort the list, filter it with tick boxes and print it.

**At the end of the day**, print the daily report. The overview is one page of numbers. The detailed one also has every name.

![The daily report](docs/guide/report.png)

**Without being asked**, the app makes a backup every day. Once a week it reminds an admin to copy one to a CD.

**Out in the sun**, click **Outdoor view** for stronger colours.

## Common questions

**Do I need a barcode scanner?**
No, you can always type the Army No. If you have a barcode scanner, plug it in and it works. The app was made with the Symbol LS2208 in mind. It reads the striped barcode on the label, but not the square code.

**What if the power goes off?**
Everything you saved is still there.

**Can two laptops share the records?**
No. Each laptop has its own.

**I am stuck. Where is the help?**
Click **Help** in the top right corner of any screen, or press F1.

The [user guide](docs/User%20guide.pdf) answers more questions on page 17.

## Keep the records safe

Everything is in the `data` folder next to the app. Treat that folder like the paper register.

- Names, Army Nos, mobile and identity card numbers are encrypted, but the key is in the same folder. Anyone who has the whole folder, or a backup, can read them.
- Printed reports, PDFs and Excel files are not encrypted.
- Never put the `data` folder, a backup or an export online.

## For developers

You need Python 3.10 or newer, and internet for the first setup. Run these from the project folder:

| To | Run |
|---|---|
| Set up | `setup.bat` |
| Start the app | `run.bat` |
| Run the tests | `venv\Scripts\python -m unittest` |
| Add five demo people | `venv\Scripts\python demo_data.py` |
| Remove them | `venv\Scripts\python demo_data.py remove` |
| Make the ZIP | `venv\Scripts\python build_zip.py` |
| Make the user guide PDF | `venv\Scripts\python docs/guide/make_guide.py` |

The tests use a temporary folder and never touch real records.

The app is written in Python. CustomTkinter draws the screens and SQLite stores the records. `python-barcode` and `qrcode` make the labels, and PyInstaller turns it all into a Windows program.

| Folder | What is in it |
|---|---|
| `app/ui` | The screens |
| `app/services` | The rules: arrivals, beds, reports, labels, logins, exports |
| `app/database` | The tables and the backups |
| `app/utils` | Encryption, dates, and checks on what people type |
| `tests` | The automatic tests |
| `docs` | The user guide, packaging notes and [testing checklist](docs/TESTING_CHECKLIST.md) |

The licence is in [LICENSE.md](LICENSE.md).
