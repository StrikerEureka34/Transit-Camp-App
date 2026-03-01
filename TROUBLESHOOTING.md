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
  venv\Scripts\activate
  pip install --upgrade pip
  pip install -r requirements.txt
  ```
- If behind a proxy:
  ```
  pip install -r requirements.txt --proxy http://proxy:port
  ```
- If specific package fails, install it individually:
  ```
  pip install customtkinter
  pip install opencv-python
  pip install pyzbar
  ```

---

### 3. Camera / webcam not working

**Problem:** QR scanner shows "Could not open webcam."

**Solutions:**
1. **Check camera connection** – ensure webcam is plugged in
2. **Check Windows camera privacy settings:**
   - Settings → Privacy → Camera → Allow apps to access camera
3. **Close other apps** using the camera (Zoom, Teams, etc.)
4. **Try manual entry** – type the System ID instead of scanning
5. **Alternative:** Enter System ID in the Scan QR → Manual Entry box

---

### 4. pyzbar import error

**Problem:** `ImportError: cannot import name 'pyzbar'` or DLL errors.

**Solutions:**
- Install **Visual C++ Redistributable** (2015-2022):
  https://aka.ms/vs/17/release/vc_redist.x64.exe
- Reinstall pyzbar:
  ```
  pip uninstall pyzbar
  pip install pyzbar
  ```
- **Fallback:** The app will automatically use OpenCV's QR detector if pyzbar is unavailable.

---

### 5. Application won't start / crashes immediately

**Problem:** `run.bat` opens and closes immediately.

**Solutions:**
1. Open Command Prompt manually:
   ```
   cd C:\path\to\Recruitment_App_Project
   venv\Scripts\activate
   python -m app.main
   ```
2. Read the error message that appears
3. Common causes:
   - Missing `venv` folder → Run `setup.bat` first
   - Corrupted database → Delete `data\transit_camp.db` (loses data!)
   - Missing `.keyfile` → Delete `data\.keyfile` AND `data\transit_camp.db`

---

### 6. QR code not printing

**Problem:** QR print button doesn't work or no dialog appears.

**Solutions:**
- The app uses the **Windows native print dialog** — make sure you have at least one printer configured in **Settings → Printers & Scanners**
- If Windows asks "How do you want to open this file?", choose **Windows Photo Viewer** or **Photos**, then print from there
- QR images are stored in `data\qr_codes\` — you can open and print them manually
- If `os.startfile` fails, the app falls back to a preview dialog with Open/Print buttons

**Auto-print on registration:**
- After registering a soldier, the print dialog opens automatically
- If you don't want to print, just close the dialog

---

### 7. "Login failed" with correct credentials

**Problem:** Can't log in even with admin/admin@123.

**Solutions:**
- Ensure you're typing exactly: `admin` / `admin@123`
- If password was changed and forgotten:
  1. Delete `data\transit_camp.db`
  2. Delete `data\.keyfile`
  3. Restart the app – a fresh database will be created
  4. ⚠ This deletes ALL data

---

### 8. Backup restore fails

**Problem:** Error when restoring from backup.

**Solutions:**
- Ensure the backup ZIP contains both `transit_camp.db` and `.keyfile`
- Close the application before manual file replacement
- After restore, **restart the application completely**

---

### 9. Excel export fails

**Problem:** Error during Excel export.

**Solution:**
```
venv\Scripts\activate
pip install openpyxl
```

---

### 10. Screen looks small / fonts too small

**Problem:** UI elements are tiny on high-DPI displays.

**Solution:**
- Right-click `run.bat` → Properties → Compatibility
- Check "Override high DPI scaling behavior"
- Set to "System (Enhanced)"

---

### 11. Date/time pickers not working

**Problem:** Calendar dropdown or time spinner doesn't appear.

**Solutions:**
- Click the **📅 button** next to the date field (not the text field itself)
- For time, use the **▲ / ▼ arrows** to increment or decrement hours/minutes
- If the calendar popup is off-screen, try maximizing the app window
- You can also type dates manually in `DD-MM-YYYY` format and times in `HH:MM` format

---

### 12. ZIP export fails or is empty

**Problem:** Export ZIP button doesn't produce a file, or the ZIP is empty.

**Solutions:**
- Ensure there is at least one soldier registered in the system
- Check the `data\exports\` folder for the output file
- Make sure no other program has the export folder locked
- Try exporting as CSV first (Admin → Export) to verify data access

---

### 13. "← Back" on scan page resets instead of going back

**This is by design.** The Back button in the scan page works in two stages:
1. **First click:** If scan results are showing, it clears them and resets the scan page
2. **Second click:** If the page is already clean, it navigates to the previous page

Use the **sidebar navigation** buttons to go directly to any page.

---

## Getting Help

If none of the above solutions work:

1. Open Command Prompt
2. Navigate to the project folder
3. Run:
   ```
   venv\Scripts\activate
   python -m app.main
   ```
4. Copy the full error traceback
5. Share with your system administrator

---

## Data Recovery

If the database is corrupted:

1. Check `data\backups\` for recent backup files
2. Use the **Backup & Restore** feature (if the app starts)
3. Or manually:
   - Copy a backup ZIP to a temporary location
   - Extract `transit_camp.db` and `.keyfile`
   - Replace the files in `data\`
   - Restart the application
