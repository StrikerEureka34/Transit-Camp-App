# Testing Checklist

Manual testing checklist for the Military Transit Camp Management System.

---

## 1. Setup & Launch

- [ ] `setup.bat` runs without errors on clean Windows machine
- [ ] Virtual environment created in `venv/`
- [ ] All dependencies install successfully
- [ ] `run.bat` launches the application
- [ ] Application window appears centred on screen
- [ ] Login screen is displayed

---

## 2. Authentication

- [ ] First login `admin` / `admin@123` works and forces a new password
- [ ] Invalid username shows error message
- [ ] Invalid password shows error message
- [ ] Empty fields show validation message
- [ ] Enter key submits login form
- [ ] Successful login navigates to Dashboard
- [ ] Username and role displayed in status bar
- [ ] Logout button works
- [ ] Logout confirmation dialog appears
- [ ] After logout, login screen shown again

---

## 3. Dashboard

- [ ] Dashboard shows Total Soldiers count
- [ ] Dashboard shows Today's Visits count
- [ ] Dashboard shows Total Visits count
- [ ] Stats update after registering a soldier
- [ ] All quick-action buttons navigate correctly
- [ ] Sidebar navigation works for all items

---

## 4. Soldier Registration

- [ ] All form fields are present and labelled
- [ ] Rank dropdown has correct values
- [ ] Mode of Dispatch dropdown has correct values
- [ ] Reporting Date auto-fills with today via **calendar picker** (📅 button)
- [ ] Reporting Time auto-fills with current time; `0800` and `08:00` both work
- [ ] Despatch Date picker works
- [ ] Despatch Time starts blank
- [ ] **Stay duration auto-calculates** when both dates/times are set
- [ ] Validation: empty Army No shows error
- [ ] Validation: empty Name shows error
- [ ] Validation: empty Mobile shows error
- [ ] Validation: invalid date format shows error
- [ ] Validation: invalid time format shows error
- [ ] Successful registration shows success message
- [ ] System ID is displayed (format: TC-YYYYMM-NNNNN)
- [ ] **Windows print dialog opens automatically** after registration
- [ ] QR code preview dialog appears after auto-print
- [ ] QR label shows correct soldier info
- [ ] "Print / Open" button opens image
- [ ] "Open Folder" button opens QR directory
- [ ] "Clear Form" resets all fields
- [ ] Multiple soldiers can be registered sequentially

---

## 5. Label Scanning

- [ ] **← Back button** visible in scan header
- [ ] Back button resets scan page when results are showing
- [ ] Back button navigates to previous page when scan page is clean
- [ ] Scan box has the cursor as soon as the page opens
- [ ] Scanning a printed label barcode shows soldier info (no key press needed)
- [ ] Scan box clears itself, and a second label can be scanned straight away
- [ ] **🔍 View Details** button navigates to Soldier Detail
- [ ] **🖨 Print Code** button opens Windows print dialog
- [ ] **🔄 Scan Again** button resets for next scan
- [ ] Manual entry field accepts System ID
- [ ] Manual lookup finds existing soldier
- [ ] Manual lookup shows error for invalid ID

---

## 6. Search

- [ ] Search by Army No returns correct results
- [ ] Search by Name returns correct results
- [ ] Search by System ID returns correct results
- [ ] "Show All" displays all soldiers
- [ ] Result count is displayed
- [ ] Alternating row colours in table
- [ ] "View" button navigates to Soldier Detail
- [ ] Empty search shows message

---

## 7. Soldier Detail

- [ ] Master details displayed correctly
- [ ] Visit history displayed with all fields
- [ ] "Edit Details" enables edit mode
- [ ] Fields become editable entries
- [ ] "Save Changes" persists updates
- [ ] "Cancel" reverts to view mode
- [ ] "Show Code" opens the label preview, with all four buttons visible
- [ ] "Print Code" prints the barcode and ID only
- [ ] "Regenerate" redraws the label
- [ ] "Add Visit" opens new visit dialog and locks the rest of the app
- [ ] "Mark as Left" records the departure on the same visit
- [ ] Visit dialog has all required fields
- [ ] Visit dialog validation works
- [ ] New visit appears in history after save
- [ ] "Back" button returns to Search or previous frame

---

## 8. Admin Panel — Users

- [ ] User list shows all users
- [ ] Create User form present
- [ ] New user creation works
- [ ] Duplicate username shows error
- [ ] Short password (<6 chars) shows error
- [ ] Disable user works
- [ ] Enable user works
- [ ] Reset Password dialog works
- [ ] Operator sees no Admin, Backup or Export

---

## 9. Admin Panel — Audit Logs

- [ ] Refresh button loads logs
- [ ] Logs show timestamp, user, action, details
- [ ] Login actions logged
- [ ] Registration actions logged
- [ ] Edit actions logged
- [ ] Export actions logged

---

## 10. Admin Panel — Export

- [ ] Export Soldiers CSV creates valid CSV file
- [ ] Export Visits CSV creates valid CSV file
- [ ] Export Excel creates .xlsx with two sheets
- [ ] Excel has proper headers and formatting
- [ ] Files open correctly in Excel/LibreOffice
- [ ] Export is logged in audit trail
- [ ] Non-admin users cannot export (if enforced)

---

## 11. Backup & Restore

- [ ] "Create Backup Now" creates ZIP in data/backups/
- [ ] Backup ZIP contains transit_camp.db and .keyfile
- [ ] Backup list shows available backups
- [ ] Restore from list works (with confirmation)
- [ ] Restore from file picker works
- [ ] Delete backup removes file
- [ ] **Export All (ZIP)** button creates ZIP bundle with CSVs
- [ ] **Export Excel** button creates .xlsx file
- [ ] Backup action is logged

---

## 12. Data Export (ZIP)

- [ ] Search page → **📦 Export ZIP** creates ZIP with current results
- [ ] Backup page → **Export All (ZIP)** creates full data ZIP
- [ ] ZIP contains soldiers CSV and visits CSV
- [ ] ZIP file opens and CSVs are valid
- [ ] Export path shown in success message

---

## 12. Security

- [ ] Passwords are not stored in plain text (check DB)
- [ ] Sensitive fields encrypted in database (check DB with DB Browser)
- [ ] System ID appears unencrypted (for indexing)
- [ ] Key file is hidden (not visible in Explorer by default)
- [ ] Operator cannot create/delete users (admin only)
- [ ] Session ends properly on logout

---

## 13. Edge Cases

- [ ] App works after removing internet connection
- [ ] Large number of records (test with 100+)
- [ ] Special characters in name (O'Brien, hyphenated names)
- [ ] Very long remark text
- [ ] Concurrent access (two instances) — expected: one will get DB locked error
- [ ] Application handles corrupted QR image gracefully

---

## 14. UI / UX

- [ ] All text is readable (large fonts)
- [ ] High contrast theme is consistent
- [ ] Keyboard navigation works (Tab between fields)
- [ ] Enter key submits forms where expected
- [ ] No unnecessary animations
- [ ] Application loads within 3 seconds
- [ ] Window is resizable and maintains layout
- [ ] Minimum window size enforced

---

## Test Environment

- **OS:** Windows _______
- **Python:** _______
- **Screen Resolution:** _______
- **Barcode reader:** Yes / No
- **Tester:** _______
- **Date:** _______
