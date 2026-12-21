# Making the ZIP to hand over

The ZIP holds a finished Windows program. The other laptop needs no Python, no internet and no setup.

## Make it

Do this on a laptop where `setup.bat` has been run.

```
venv\Scripts\python -m pip install pyinstaller
venv\Scripts\python build_zip.py
```

The first line is needed once, with internet. The second takes about a minute and makes `TransitCamp_v1.1.0.zip`, about 25 MB.

`build_zip.py` runs the finished program once before it makes the ZIP. It registers someone, makes a label, a report, an export and a backup, and opens every screen. If anything fails, it says why and makes no ZIP. It also stops if records or a key would end up in the ZIP.

## What is in it

```
Transit Camp/
  Transit Camp.exe      double-click this
  READ ME FIRST.txt     from INSTALL.txt
  User guide.pdf
  _internal/            parts of the program
```

The app makes its own empty `data` folder the first time it starts.

## Before you hand it over

- [ ] All tests pass: `venv\Scripts\python -m unittest`
- [ ] For a new version, change `APP_VERSION` in `app/config.py`
- [ ] If a screen changed, update the pictures in `docs/guide` and make the guide again
- [ ] Try the ZIP on another laptop, without internet
- [ ] Go through [the testing checklist](TESTING_CHECKLIST.md) with the real scanner and printer

## Good to know

- The program is not signed, so Windows or an antivirus may ask about it. The user guide explains what to click. A ZIP copied from a USB drive usually raises no question.
- It runs on 64-bit Windows 10 and 11.
- To update a camp, they copy their `data` folder into the new version. The steps are on page 15 of the user guide.
