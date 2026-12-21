# Troubleshooting Guide

## Common Issues & Solutions

---

### 1. "Python is not installed or not in PATH"

**Problem:** `setup.bat` reports Python is missing.

**Solution:**
1. Download Python 3.10+ from https://www.python.org/downloads/
2. During installation, **CHECK** the box: ✅ "Add Python to PATH"
3. Restart your computer
4. Run `setup.bat` again

**Verify:** Open Command Prompt and type:
```
python --version
```
Should show `Python 3.10.x` or higher.

---

### 2. "pip install" fails / dependency errors

**Problem:** Setup fails while installing packages.

**Solutions:**
- Ensure you have **active internet connection**
- Try running manually:
  ```
  venv\Scripts\python -m pip install -r requirements.txt
  ```
- If behind a proxy:
  ```
  pip install -r requirements.txt --proxy http://proxy:port
  ```
- If specific package fails, install it individually:
  ```
  pip install customtkinter
  ```

---

### 3. Barcode reader not working

**Problem:** Scanning a label does nothing on the In camp screen.

**Solutions:**
1. **Scan the striped barcode**, not the square QR code – 1D laser readers cannot read QR codes
2. **Scan a printed label** – many laser readers cannot read a screen
3. **Old label with no stripes?** Open the soldier's page and click **Print label**
4. **Click the scan box** on the In camp screen, then scan again
5. **Test the reader in Notepad** – it should type the ID. If not, re-plug it or try another USB port
6. **Type the Army No** by hand and press Enter

---

### 4. Application won't start / crashes immediately

**Problem:** `run.bat` opens and closes immediately.

**Solutions:**
1. Open Command Prompt manually:
   ```
   cd C:\path\to\Recruitment_App_Project
   venv\Scripts\python -m app.main
   ```
2. Read the error message that appears
3. Common causes:
   - Missing `venv` folder → Run `setup.bat` first
   - Corrupted database → Delete `data\transit_camp.db` (loses data!)
   - Missing `.keyfile` → Delete `data\.keyfile` AND `data\transit_camp.db`

---

### 5. Barcode not printing

**Problem:** Print label button doesn't work or no dialog appears.

**Solutions:**
- The app uses the **Windows native print dialog** — make sure you have at least one printer configured in **Settings → Printers & Scanners**
- If Windows asks "How do you want to open this file?", choose **Windows Photo Viewer** or **Photos**, then print from there
- If the only printer listed is **Microsoft Print to PDF**, no real printer is installed yet
- Print images (`..._print.png`) are stored in `data\qr_codes\` — you can open and print them manually
- If the app shows a print error, use **Show label** on the soldier's page and open the file from there

**Auto-print on registration:**
- After registering a soldier, the print dialog opens automatically
- If you don't want to print, just close the dialog

---

### 6. "Login failed" with correct credentials

**Problem:** Can't log in.

**Solutions:**
- The first login ever is `admin` / `admin@123`; after that, use the password you chose
- Forgot an operator's password? An admin can reset it in **Admin → Users**
- Forgot the only admin password? **Copy the `data` folder somewhere safe first**, then:
  1. Delete `data\transit_camp.db`
  2. Delete `data\.keyfile`
  3. Restart the app – a fresh database will be created
  4. ⚠ This deletes ALL data

---

### 7. Backup restore fails

**Problem:** Error when restoring from backup.

**Solutions:**
- Ensure the backup ZIP contains both `transit_camp.db` and `.keyfile`
- Close the application before manual file replacement
- After restore, **restart the application completely**

---

### 8. Excel export fails

**Problem:** Error during Excel export.

**Solution:**
```
venv\Scripts\python -m pip install openpyxl
```

---

### 9. Screen looks small / fonts too small

**Problem:** UI elements are tiny on high-DPI displays.

**Solution:**
- Right-click `run.bat` → Properties → Compatibility
- Check "Override high DPI scaling behavior"
- Set to "System (Enhanced)"

---

### 10. Date or time not accepted

**Problem:** The calendar does not appear, or a time is refused.

**Solutions:**
- Click the small button next to the date box
- Type times in 24-hour form: `0800` or `08:00`
- If the calendar popup is off-screen, try maximizing the app window
- You can also type dates manually in `DD-MM-YYYY` format

---

### 11. ZIP export fails or is empty

**Problem:** Export button doesn't produce a file, or the ZIP is empty.

**Solutions:**
- Ensure there is at least one soldier registered in the system
- Check the `data\exports\` folder for the output file
- Make sure no other program has the export folder locked
- Try exporting as CSV first (Admin → Export) to verify data access

---

### 12. No bed is suggested, or the beds are wrong

**Problem:** The bed box is empty, or the buildings do not match your camp.

**Solutions:**
- Every bed for that rank is taken. Pick another building, or choose **Other** and type a place such as `Tent 2`
- An admin can change the buildings in **Admin → Beds**
- Someone who has left is still in the list? Click **Mark left** and their bed is free again

---

### 13. Someone is missing from the In camp list

**Solutions:**
- Check that **Show** says **Everyone**
- Look at the next pages: a long list shows 50 people at a time
- Look them up in **Search**. If it says **Left**, open them and click **New arrival**

---

### 14. "Cannot open the records" when starting

**Problem:** The key file `data\.keyfile` is missing or belongs to another copy of the app.

**Solutions:**
- Copy `.keyfile` back into `data` from the original computer. It is hidden: in Explorer turn on **View → Show → Hidden items**
- Or open your latest backup ZIP and copy `.keyfile` from inside it
- When moving the app, always copy the whole `data` folder, including hidden files

---

## Getting Help

If none of the above solutions work:

1. Open Command Prompt
2. Navigate to the project folder
3. Run:
   ```
   venv\Scripts\python -m app.main
   ```
4. Copy the full error traceback
5. Share with your system administrator

---

## Data Recovery

If the database is corrupted:

1. Check `data\backups\` for recent backup files
2. Use the **Backup** screen (if the app starts)
3. Or manually, with the app **closed**:
   - Copy a backup ZIP to a temporary location
   - Extract `transit_camp.db` and `.keyfile`
   - Delete `transit_camp.db-wal` and `transit_camp.db-shm` in `data\` if they exist
   - Replace the files in `data\`
   - Restart the application
