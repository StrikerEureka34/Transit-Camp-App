# Down and Up registers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One Register screen for the Down and Up books, new boxes (Unit, Fmn, Came by, Type of move), and a "To enter" checklist with Copy, Entered, Edit and Flag.

**Architecture:** New columns on `soldiers` and `visits`, added at start-up like `expected_date` was. Rules live in `SoldierService`; screens only call it. The checklist is a new frame on the top menu, built on the existing `Table`.

**Tech Stack:** Python 3.12, CustomTkinter, SQLite, unittest (`tests/ui.py` drives the real window).

**Spec:** `docs/superpowers/specs/2026-12-22-down-up-registers-design.md`

## Global Constraints

- Words on screen: plain and short, no long dashes, no icons (memory: plain-ui-style).
- Nothing new may stop a save. New boxes are optional or filled in by the app (memory: automate-never-block).
- No name and no flag note in the Activity list (`audit_log` is not encrypted).
- `check_note` is encrypted, like `name`.
- Move words: `Posting, Leave, Duty, SD Relief`. Travel words: `Civ Flight, CF, Charter, Airbus, Cvy`. Directions: `Down, Up`.
- Works in a window 1024 dots wide.
- Version `1.3.0`. Commits: title line only, no co-author. Do not push.
- Run tests from the git folder: `../venv/Scripts/python.exe -m unittest tests.test_11_registers -v`. Full run: `bash "$D/rt.sh" "$PWD" 12` (all groups must pass).

## Review Focus

1. Records from 1.2 upgraded at start-up: the Unit move happens once, in one transaction, with one backup first. A later restart must not move a newly typed Fmn into Unit. (Task 1)
2. A person who left before their arrival was entered: one row, part "Arrival and departure", one Entered clears both. (Task 2)
3. Undo after Entered puts the row back, and Undo after Mark left clears the departure mark. (Task 2)
4. Switching an entered stay from Down to Up, or changing its arrival time, puts the arrival part back on the list. (Task 2)
5. All four row buttons stay inside a 1024-dot window. (Task 4)

---

### Task 1: Records

**Files:**
- Modify: `app/database/schema.py`, `app/database/db_manager.py`, `app/config.py`
- Test: `tests/test_11_registers.py` (new)

**Interfaces:**
- Produces: columns `soldiers.unit`, `soldiers.check_note`, `visits.direction`, `visits.move_type`, `visits.came_by`, `visits.entered_arrival`, `visits.entered_departure`. `DatabaseManager.ENCRYPTED_FIELDS` includes `check_note`. `create_soldier`, `update_soldier`, `_insert_visit` and `update_visit` read and write the new columns. `visits_with_soldiers()` also returns `unit` and `check_note`. `config.DIRECTIONS`, `config.MOVE_TYPES`, and `'CF'` in `config.DISPATCH_MODES` after `'Civ Flight'`.

- [ ] **Step 1: Write the failing tests** in `tests/test_11_registers.py`, class `Records`:
  - `test_records_from_1_2_get_the_new_columns_and_unit_takes_the_old_box`: build a 1.2 database by hand (the old `CREATE TABLE` text, one soldier with `fmn='12 JAK LI'`). Open it with `DatabaseManager`. Assert `unit == '12 JAK LI'`, `fmn == ''`, one backup made. Set `fmn='9 Mtn Bde'`, drop connections, open again: `fmn` still `'9 Mtn Bde'`.
  - `test_the_flag_note_is_stored_locked`: save `check_note='Name spelt wrong'`. The raw column does not contain `'spelt'`. `get_soldier_by_id` gives the note back.
  - `test_new_visit_boxes_are_kept`: `create_visit` with `direction='Up'`, `move_type='Leave'`, `came_by='CF'`. `get_visit` returns them.
- [ ] **Step 2:** Run. Expected: FAIL (no such column).
- [ ] **Step 3: Implement.** `_init_db` adds every missing column with `ALTER TABLE` inside one `with conn:` block, after one `create_backup()`. When `unit` is among those added, run `UPDATE soldiers SET unit = fmn, fmn = ''` in the same block. Extend the column tuples in `create_soldier`, `update_soldier`, `_insert_visit` and `update_visit`.
- [ ] **Step 4:** Run `tests.test_11_registers` and `tests.test_1_data_safety`. Expected: PASS.
- [ ] **Step 5:** Commit "Store Down or Up, the type of move, unit and a flag note".

### Task 2: Rules in SoldierService

**Files:**
- Modify: `app/services/soldier_service.py`
- Test: `tests/test_11_registers.py`

**Interfaces:**
- Consumes: Task 1 columns and config lists.
- Produces:
  - `ARRIVAL_PART = ('direction', 'reporting_date', 'reporting_time', 'came_by', 'move_type', 'bed_no', 'remark')` and `DEPARTURE_PART = ('despatch_date', 'despatch_time', 'mode_of_dispatch')`, module level.
  - `starting_values(self, soldier_id: int | None) -> dict` with keys `direction`, `move_type`, `came_by`. Direction is the opposite of the person's last stay with a direction, else setting `last_direction`, else `'Down'`. `move_type` is the person's last one, else `''`. `came_by` is setting `last_came_by` if it was saved today, else `''`.
  - `to_enter(self, direction: str | None = None) -> list[dict]`: visits joined to soldiers, oldest first, each with `part` set to `'Arrival'`, `'Departure'` or `'Arrival and departure'`.
  - `mark_entered(self, visit_id, user_id=None, username='') -> dict` stamps every part `to_enter` shows for it, and returns the old `{'entered_arrival', 'entered_departure'}` for Undo. `restore_entered(self, visit_id, old: dict)`.
  - `set_flag(self, soldier_id, note, user_id=None, username='')` and `clear_flag(...)`. Audit `FLAG` and `CLEAR_FLAG` with the `system_id` only.
  - `register_soldier` and `add_visit` save `last_direction` and `last_came_by` (as `'dd-mm-yyyy|Cvy'`). `update_visit` clears `entered_arrival` when an `ARRIVAL_PART` value changed, and `entered_departure` when a `DEPARTURE_PART` value changed. `update_soldier` clears `check_note`, and clears `entered_arrival` on the open or newest stay when the Army No changed. `undo_left` clears `entered_departure`. Audit `ENTERED` with `system_id` and part.

- [ ] **Step 1: Write the failing tests**, class `Rules`:
  - `test_a_stay_waits_for_its_arrival_then_for_its_departure`: register with `direction='Down'`. `to_enter('Down')` has 1 row, part `'Arrival'`. `mark_entered` empties the list. `mark_left` brings it back with part `'Departure'`. `to_enter('Up') == []`.
  - `test_someone_gone_before_entry_needs_both_parts_once`: register, `mark_left`, row part `'Arrival and departure'`, one `mark_entered` and the list is empty.
  - `test_undo_brings_the_row_back`: `restore_entered` with the returned dict, row back. `undo_left` clears `entered_departure`.
  - `test_changing_an_entered_arrival_puts_it_back`: after `mark_entered`, `update_visit` changing `direction` to `'Up'` puts the row on `to_enter('Up')`. A rank change via `update_soldier` does not.
  - `test_stays_from_before_never_wait`: a visit with `direction=''` is never listed.
  - `test_starting_values`: no history gives `'Down'`. After a Down stay with `move_type='Leave'` the person gets `{'direction': 'Up', 'move_type': 'Leave'}`. A new person gets the last direction saved.
  - `test_a_flag_clears_when_details_are_saved_and_stays_out_of_activity`: `set_flag(note='Name spelt wrong')`, the note is in `get_soldier_by_id`, and `'spelt'` is in no audit row. `update_soldier` clears it.
- [ ] **Step 2:** Run. Expected: FAIL (`to_enter` missing).
- [ ] **Step 3: Implement** the interfaces above. `to_enter` filters `visits_with_soldiers` with a `keep` on raw rows: has a direction, and either `entered_arrival` is empty, or `despatch_date` is set and `entered_departure` is empty.
- [ ] **Step 4:** Run `tests.test_11_registers`, `tests.test_5_camp`, `tests.test_3_records`. Expected: PASS.
- [ ] **Step 5:** Commit "Track what is still to enter into the Army software".

### Task 3: Register, Arrival, Edit visit and Edit details boxes

**Files:**
- Modify: `app/ui/components/forms.py`, `app/ui/register_frame.py`, `app/ui/arrival_frame.py`
- Test: `tests/test_11_registers.py`, and existing UI tests that type into `boxes['fmn']`

**Interfaces:**
- Consumes: `starting_values`, `MOVE_TYPES`, `DIRECTIONS`.
- Produces: `VisitFields.direction` is a `ctk.StringVar` shown as a two-button `CTkSegmentedButton` ("Down", "Up") on its own top row. `VisitFields.came_by` and `VisitFields.move_type` are StringVars shown as option menus. `VisitFields.values()` includes all three. `VisitFields.start(values: dict)` sets them for a new stay. `DetailFields.boxes` has `unit` and `fmn` in place of the single box.

- [ ] **Step 1: Write the failing tests**, class `Screens(UITest)`:
  - `test_register_saves_down_or_up_and_the_new_boxes`: on Register, pick Up, Came by `'CF'`, Type `'Leave'`, Unit `'5 GR'`, Fmn `'7 Div'`. Register. The saved visit and soldier have these values.
  - `test_a_returning_person_starts_on_the_other_register`: a person with a Down stay who has left. `open_code(army_no)` opens Arrival with direction `'Up'` and their last type of move.
  - `test_edit_visit_shows_and_saves_the_new_boxes`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** `RegisterFrame.clear()` and `ArrivalFrame.open()` call `fields.start(svc.starting_values(id or None))`. `EditVisit` shows the saved values. Replace `'fmn'` with `'unit'` in `RegisterFrame.refresh`. Update the old tests that used `boxes['fmn']`.
- [ ] **Step 4:** Run `tests.test_11_registers`, `tests.test_3_ui`, `tests.test_4_ui`, `tests.test_1_ui`. Expected: PASS.
- [ ] **Step 5:** Commit "Add Down or Up, Came by, Type of move, Unit and Fmn to the forms".

### Task 4: To enter screen, flag and Down/Up filter

**Files:**
- Create: `app/ui/to_enter_frame.py`
- Modify: `app/ui/app_window.py` (menu item and count), `app/ui/in_camp_frame.py` (filters, red name), `app/ui/soldier_detail_frame.py` (flag line with Clear)
- Test: `tests/test_11_registers.py`

**Interfaces:**
- Consumes: `to_enter`, `mark_entered`, `restore_entered`, `set_flag`, `clear_flag`, `EditDetails`.
- Produces: `ToEnterFrame(parent, ctrl)` with `refresh()` and `direction: ctk.StringVar`. `AppWindow.update_to_enter_count()` sets the menu text to `"To enter"` or `"To enter (N)"`. It is called from `refresh()` and after Entered and Undo. `FlagDialog(ctrl, soldier, on_saved)` in `forms.py`: one note box, Save and Cancel. `camp_filters` gains `"Down"` and `"Up"`.

- [ ] **Step 1: Write the failing tests:**
  - `test_to_enter_copies_marks_and_undoes`: register 2 Down people and 1 Up. The menu says `To enter (3)`. The Down list shows 2 rows. Copy puts the Army No on `app.clipboard_get()`. Entered leaves 1 row and `To enter (2)`. Undo in the strip brings back 2 rows.
  - `test_flag_shows_on_the_lists_and_the_page_until_cleared`: Flag with a note. The note text shows under the row and on the person's page. The In camp name cell is red. Clear on the page removes it.
  - `test_in_camp_can_show_only_down_or_up`.
  - `test_the_row_buttons_fit_in_a_small_window`: `geometry('1024x700')`. Every row button's right edge is within the window.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Columns: Army No, Rank, Name, Arrived, Came by, Move, Left, Going by, Bed, Remark, Part. Buttons: Copy, Entered, Edit, Flag. Row click opens the person's page. A flagged row shows `"Check: <note>"` in red below it (a second Table row with only that cell is fine). If the buttons do not fit at 1024, drop Remark from the columns first.
- [ ] **Step 4:** Run `tests.test_11_registers`, `tests.test_8_many`, `tests.test_9_first_start`. Expected: PASS.
- [ ] **Step 5:** Commit "Add the To enter checklist with Copy, Entered, Edit and Flag".

### Task 5: Unit and Fmn everywhere else

**Files:**
- Modify: `app/ui/in_camp_frame.py`, `app/ui/search_frame.py`, `app/ui/soldier_detail_frame.py`, `app/ui/arrival_frame.py`, `app/services/report_service.py`, `app/services/export_service.py`, `app/services/qr_service.py`, `app/database/db_manager.py` (`search_soldiers` looks in `unit` too)
- Test: existing tests in `tests/test_6_report.py`, `tests/test_3_records.py`, plus one in `test_11_registers.py`

- [ ] **Step 1: Write the failing test** `test_unit_is_shown_searched_and_exported`: a person with unit `'5 GR'` and fmn `'7 Div'`. Searching `'5 GR'` finds them. The In camp Unit cell is `'5 GR'`. The CSV export has columns `Unit`, `Fmn`, `Down or Up`, `Type of move`, `Came by`.
- [ ] **Step 2:** Run. Expected: FAIL.
- [ ] **Step 3: Implement.** Every "Unit" display uses `unit`. The person's page and Arrival show `"5 GR, 7 Div"`. The on-screen label shows `Unit:` and `Fmn:` lines.
- [ ] **Step 4:** Run `tests.test_11_registers`, `tests.test_6_report`, `tests.test_3_records`. Expected: PASS.
- [ ] **Step 5:** Commit "Show Unit and Fmn apart everywhere".

### Task 6: Guide, version and package

**Files:**
- Modify: `docs/guide/guide.html`, guide pictures, `docs/User guide.pdf`, `README.md`, `app/config.py` (`APP_VERSION = "1.3.0"`), `../DEVELOPER_GUIDE.md` (outer, not in git)

- [ ] **Step 1:** Guide: on the Register and Arrival pages, describe Down/Up and the new boxes. Add a page "Copying into the Army software". Add a "To enter" row to the desk summary. Fix the index. Page 1 says Version 1.3. Retake pictures with scratchpad `shots.py` (add a `to_enter` shot). Rebuild the PDF. Check with `pdfcheck`: index correct, no long dashes.
- [ ] **Step 2:** README: one line on To enter. Developer guide: test count and a `test_11_registers` row.
- [ ] **Step 3:** Full test run: all groups pass.
- [ ] **Step 4:** `build_zip.py`. Expected: "Ready ... TransitCamp_v1.3.0.zip". Check: no `.db` or `.keyfile` inside, and the guide inside matches. Delete our own `TransitCamp_v1.2.0.zip`.
- [ ] **Step 5:** Commit "Explain the Down and Up registers and To enter in the guide". Copy to the user's folder when their app is closed (same checks as before).
