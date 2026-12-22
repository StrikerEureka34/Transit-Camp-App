# Testing Checklist

Things to try by hand on the camp laptop. The automatic tests cover the rest:
`venv\Scripts\python -m unittest`

## 1. Start and log in

- [ ] The ZIP works on a laptop without Python and without internet
- [ ] The first start asks for a password, then offers to set the beds
- [ ] **Help** opens the user guide
- [ ] An operator sees no Admin, Backup or Export

## 2. Reader and labels

- [ ] Register someone, print the label on **paper**
- [ ] Scan the striped barcode: their page opens without a key press
- [ ] Mark them left, scan again: Register opens filled in from their record
- [ ] Click **Scan** at the top on another screen and scan someone in camp: their page opens, with a note at the bottom saying why
- [ ] The label shows only the codes and the ID, no name

## 3. Arrivals and departures

- [ ] An unknown Army No opens Register with the number filled in
- [ ] The date, time and a free bed are filled in and can be changed
- [ ] Changing the rank changes the suggested building
- [ ] A taken bed shows who has it, and can still be saved
- [ ] **Mark left** works in one click, and **Undo** brings them back

## 4. Lists

- [ ] Every heading on In camp and Search sorts both ways
- [ ] **Show**: Down and Up ticked shows both; Down and Overdue shows only overdue Down people
- [ ] **Show** filters, and the count next to it is right
- [ ] With more than 50 people, **Next page** reaches everyone
- [ ] **Print this list** matches the screen

## 5. Daily report

- [ ] Overview fits on one page
- [ ] Detailed names everyone, and every page has its number
- [ ] Opening + arrived - left = closing
- [ ] Both print properly on the camp printer

## 6. Beds

- [ ] Admin can add, edit, move up and remove a building
- [ ] Renaming a building moves the people in it
- [ ] Removing a building with people in it warns first, and nobody disappears

## 7. Backup

- [ ] Opening the app makes today's backup
- [ ] **Copy to a CD** puts it on a CD that takes files, or opens the CD window with the backup waiting; **Finish burning** puts it on a blank CD
- [ ] **Copy to a folder** puts it in the folder
- [ ] Restore works on a **copy** of the app folder

## 8. Screens

- [ ] Outdoor view can be read in sunlight, Indoor view is easy on the eyes
- [ ] Everything fits on the camp laptop's screen

---

## Test Environment

- **OS:** Windows _______
- **Python:** _______
- **Screen Resolution:** _______
- **Barcode reader:** Yes / No
- **Tester:** _______
- **Date:** _______
