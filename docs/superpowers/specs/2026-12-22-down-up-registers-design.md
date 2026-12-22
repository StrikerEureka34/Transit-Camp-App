# Down and Up registers, and the "To enter" checklist

Design, 22 Dec 2026. Version 1.3.0 of the app.

## Why

The camp keeps two paper registers:

- **Down**: people heading to the lower areas, on leave, duty or a posting. They leave by air.
- **Up**: people heading up to the forward units, mostly back from leave. They arrive by air and go on by convoy.

Every person also has to be entered into the Army's own movement software. That software fills in a person's details from the Army No and uploads them, but it knows nothing about running the camp (beds, who is in, days held), and it cannot save or read a file.

The aim is to replace the two paper books with this app. The clerk keeps both programs open side by side and copies from this app into the Army software, instead of reading from the book. It has to be quick, hard to get wrong, and easy to check.

## Goals

- One Register screen serves both books, with a **Down / Up** switch.
- The boxes match the papers and the Army software: Unit and Fmn apart, the type of move, how the person came.
- A **To enter** checklist lists every stay whose arrival or departure part is not yet in the Army software, in the order that software asks for it.
- Wrong details can be fixed from the checklist, or flagged when they cannot be fixed straight away.

## Not doing

- No link to the Army software. It cannot save or read a file. Ask on site whether that can change.
- No printed Down or Up register. The user said it is not needed.
- No "Counter" box (Up paper, box 8). Clerks can use Remark.
- No "Course" as a type of move. The Army software has no such choice.
- No change to the daily report, apart from Unit and Fmn (below).
- No typing into the Army software for the clerk.

## Must not happen

- Down or Up, or any new box, stopping a save. Everything new is optional or filled in by the app, and can be changed in one click (see the "automate, never block" rule).
- A person's name in the Activity list. It is not encrypted.
- The checklist filling up with old stays the day the update is installed.

## Approaches considered

1. **Add to the screens the app already has.** Chosen. One form to learn. A returning person still comes up filled in from their Army No.
2. **Separate Down register and Up register screens,** each like its paper. Closer to the books, but the clerk has to pick a screen before typing, and most of the form would exist twice.
3. **Ticks on the In camp list instead of a new screen.** Does not work: departures are entered after people have left, and by then they are no longer on that list.

## What the user sees

### Register and Arrival

```
Register     [ Down ]  [ Up ]

Army No [          ]  Rank [    ▾]  Name [                    ]
Unit    [          ]  Fmn  [          ]  I-card [        ]  Mobile [        ]
Arrived [22-12-2026] [08:00]   Came by [Cvy ▾]   Type of move [Leave ▾]
Expected to leave [          ]   Bed [Barrack A-3 ▾]   Remark [              ]
```

- **Down / Up** is filled in by the app: the opposite of the person's last stay, if that stay had one. Otherwise, the last choice made on this laptop. One click changes it.
- **Came by** is new. The choices are those of "Travelled by": Civ Flight, CF, Charter, Airbus, Cvy (CF is new). It starts with the last choice made today, else blank.
- **Type of move** is new. The choices are Posting, Leave, Duty, SD Relief, the same words as the Army software. It starts with the person's last type of move, else blank.
- **Unit** and **Fmn** replace the single "Unit or formation" box.
- The Arrival screen (a returning person) and **Edit visit** get the same new boxes.
- **Travelled by** (how they left) is still filled in when they leave, as now.

### To enter

A new item on the top menu, **To enter**, shows how many are waiting, for example "To enter (7)". It is open to every user, not only admins.

```
To enter       [ Down ]  [ Up ]                       7 waiting

Army No    Rank Name          Arrived       Came by  Move   Left          Going by  Bed   Remark  Part
15123456K  Nk   Suresh Patil  22 Dec 08:00  Cvy      Leave                          A-2           Arrival      Copy  Entered  Edit  Flag
14987654M  Sep  Deepak Yadav  20 Dec 17:40  Cvy      Duty   22 Dec 06:00  Civ Flight A-3          Departure    Copy  Entered  Edit  Flag
           Check: unit is different in the Army software
```

- The columns follow the Army software's form: Army No, then the arrival part, then the departure part, then bed and remark. Rank and name are there to compare with what the Army software fills in, not to type.
- **Part** says what is still to enter: Arrival, Departure, or Arrival and departure (someone who left before their arrival was entered).
- **Copy** puts the Army No on the clipboard. The builder may make a click on the Army No do this instead, if the list allows it.
- **Entered** marks every part shown in that row as done. The row goes, and comes back for the departure part once the person leaves. An Undo strip appears, like after Mark left.
- **Edit** opens the same Edit details box as the person's page.
- **Flag** asks for a short note. A click elsewhere on the row opens the person's page, as on every other list.
- Oldest first. Down and Up are kept apart because the Army software has separate Down and Up forms.

### The flag

- It shows in red under the row on To enter, as a red name on the In camp list, and as a red line with the note on the person's page, where **Clear** removes it.
- It clears by itself when someone saves the person's details with Edit details.
- Anyone can flag and clear.

### In camp

The Show menu gets **Down** and **Up**.

## Rules

- A stay is on the To enter list when it has Down or Up, and either its arrival part is not entered, or the person has left and the departure part is not entered.
- Stays from before 1.3.0 have no Down or Up, so they never appear on the list.
- The arrival part is Down / Up, arrived date and time, Came by, Type of move, bed and remark. The departure part is the left date and time and Travelled by. (My call.)
- If a box of an entered part changes afterwards (for example the arrival time in Edit visit), that part goes back on the list, so the Army software can be corrected. A change to the person's own details (rank, name, unit) does not, because the Army software fills those in from the Army No. A change to the Army No does put the arrival part back. (My call.)
- **Undo** after Mark left also clears the departure part's "entered" mark.
- **Delete visit** removes the stay from the list too.
- Activity notes **ENTERED** (camp number and part), **FLAG** and **CLEAR_FLAG** (camp number only). The note is never put in Activity.

## Records

- `soldiers.unit`: new. When the column is first added, the existing `fmn` value moves into `unit` and `fmn` becomes empty, because the old box was mostly used for the unit.
- `soldiers.check_note`: new. Stored encrypted like the name, since a note may contain one. Empty means not flagged.
- `visits.direction` ('Down' or 'Up'), `visits.move_type`, `visits.came_by`: new.
- `visits.entered_arrival`, `visits.entered_departure`: new. Date and time it was marked, or empty.
- The update adds the columns, with one backup first, the same way `expected_date` was added. The records must keep working if the app is closed halfway.
- Wherever the app shows or prints "Unit" (In camp, Search, reports, the CSV export, the label on screen, a person's page and Arrival), it now uses `unit`, and also shows Fmn where there is room. Search looks in both.
- The CSV export also gets Down/Up, Type of move and Came by. (My call.)

## Help

- The guide pages on registering and arrivals show Down and Up and the new boxes. Retake the pictures.
- A new page, **Copying into the Army software**: the To enter list, Copy, Entered, Edit and Flag.
- The desk summary gets a "To enter" row. The version on page 1 says 1.3.
- README and the developer guide: one line each.

## Left to the builder

- Copy as a button or as a click on the Army No.
- Column widths, and which columns to drop first in a window only 1024 dots wide (Remark first).
- Where the number "(7)" is refreshed, as long as it is right after every save, Entered and Undo.
- Tests: a new `tests/test_11_registers.py`, and changes to the tests that use the "Unit or formation" box.

## To ask on site

- Can the Army software save or read a file?
- The exact choices in its Mode list, so "Came by" and "Travelled by" can use the same words.
