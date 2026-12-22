# Troubleshooting

For the person who looks after the app. Everyday questions are in the [user guide](docs/User%20guide.pdf), pages 17 to 19.

Before you change anything in the `data` folder, close the app and copy the whole folder somewhere safe.

## The app does not start

Look at the end of `data\error_log.txt`. Every problem is written there with the date and the version.

| What it says | What to do |
|---|---|
| Cannot save here | The folder is read-only. Move the whole Transit Camp folder to the Desktop or Documents. |
| Cannot open the records | `data\.keyfile` is missing or comes from another copy. It is a hidden file: in Explorer, turn on **View > Show > Hidden items**. Copy it back from the original laptop, or take it out of a backup ZIP. |
| The records are damaged | Click **Yes** to bring back the latest backup. The damaged file stays in `data` with a name ending in `before_restore`. |
| Nothing at all | Check whether the antivirus removed a file. Allow the folder, then extract the ZIP again and copy the `data` folder into it. |

## The only admin forgot the password

Nobody can recover it. If a backup was made while an older password was in use, restore it and log in with that password. Otherwise the records cannot be opened through the app. This is why every camp should have two admins.

To start again with an empty app, move the `data` folder away. Do not delete it. The app makes a new one.

## Restore by hand

Use this when the app cannot open its Backup screen.

1. Close the app.
2. Copy the `data` folder somewhere safe.
3. Open a ZIP from `data\backups` or the USB drive. It holds `transit_camp.db` and `.keyfile`.
4. Delete `transit_camp.db-wal` and `transit_camp.db-shm` from `data` if they are there.
5. Copy both files from the ZIP into `data`, and replace the old ones.
6. Start the app.

## Wrong dates or times

The app uses the laptop's clock. On an old laptop the small battery inside can be empty, and then the clock goes back when it is switched off. Set the clock in Windows and replace that battery. Correct visits with **Edit visit**.

## The scanner does nothing

1. Open Notepad and scan a printed label. The scanner should type something like `TC-202612-00001`.
2. If nothing appears, try another USB port and another cable.
3. If it works in Notepad but not in the app, click the scan box on **In camp** first.

Laser scanners read the striped barcode on paper. They do not read the square QR code or a screen.

## A label or report does not print

Labels and reports go through Windows, to the default printer. Print a test page from **Settings > Printers & scanners**. The label pictures are in `data\qr_codes` and the reports in `data\reports`, so you can also open and print them yourself.

## Running from the source code

- `run.bat` says that setup has not been run: run `setup.bat` first. It needs internet.
- A package fails to install: run `venv\Scripts\python -m pip install -r requirements.txt` and read the last lines.
- To see errors as they happen: `venv\Scripts\python -m app.main`
