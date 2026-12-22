"""
Ten made-up people for showing the app: Down and Up stays, people still in camp and
gone today, and a To enter list with things waiting. Close the app first.

    venv\\Scripts\\python demo_data.py            add them
    venv\\Scripts\\python demo_data.py remove     take them out again

A backup is made before anything changes. Their Army Nos all start with DEMO.
"""
import os
import sys
from datetime import date, timedelta

from app.database.backup import create_backup
from app.services.soldier_service import SoldierService, suggest_bed
from app.utils.validators import normalise_army_no

# rank, name, unit, fmn, direction, days since arrival, arrival time, came by, type of move, remark,
# days until expected to leave (None: not set), left today by (None: still in camp),
# entered into the Army software ('arrival': only the arrival, 'all': everything, None: nothing)
PEOPLE = [
    ('Maj', 'Demo Arjun Rathore', '5 GR', '7 Div', 'Down', 3, '14:20', 'Civ Flight', 'Posting', 'Posting', 2, None, None),
    ('Capt', 'Demo Vikram Chauhan', '16 Raj Rif', '25 Inf Div', 'Up', 2, '09:10', 'Charter', 'Leave', 'Leave in', 1, None, None),
    ('Sub', 'Demo Harpal Singh', '8 JAK LI', '9 Mtn Div', 'Down', 4, '21:45', 'CF', 'Duty', 'TD', 0, None, 'all'),
    ('Nb Sub', 'Demo Mohan Lal', '2 Assam', '17 Mtn Div', 'Up', 1, '07:30', 'CF', 'Posting', 'Posting in', None, None, 'all'),
    ('Hav', 'Demo Ram Kumar', '11 Rajput', '12 Inf Div', 'Down', 2, '16:00', 'Cvy', 'SD Relief', 'Course', 3, None, None),
    ('Nk', 'Demo Suresh Patil', '6 Sikh LI', '14 Inf Div', 'Up', 0, '06:40', 'Charter', 'Leave', 'Leave in', 10, None, None),   # flagged
    ('Sep', 'Demo Gurmeet Dhillon', '4 Madras', '3 Inf Div', 'Up', 1, '18:25', 'CF', 'Posting', 'Posting in', 5, None, None),
    ('L/Nk', 'Demo Imran Khan', '14 Kumaon', '6 Mtn Div', 'Down', 5, '10:15', 'Airbus', 'Posting', 'Posting', None, 'Civ Flight', 'arrival'),
    ('Sep', 'Demo Dinesh Yadav', '3 Dogra', '10 Inf Div', 'Up', 6, '12:05', 'CF', 'Duty', 'TD in', None, 'Cvy', None),
    ('Lt', 'Demo Rohan Mehta', '12 Garh Rif', '9 Inf Div', 'Down', 4, '08:50', 'Charter', 'Leave', 'Course', None, 'Charter', 'all'),
]


def _demo_people(svc) -> list[dict]:
    return [s for s in svc.get_all() if normalise_army_no(s['army_no']).startswith('DEMO')]


def add() -> int:
    svc, today = SoldierService(), date.today()
    if _demo_people(svc):
        return 0
    create_backup()
    for i, (rank, name, unit, fmn, way, ago, time, came_by, move, remark, until, left_by, entered) in enumerate(PEOPLE, 1):
        building, bed = suggest_bed(svc.beds(), rank)
        ok, message, _ = svc.register_soldier({
            'army_no': f'DEMO-{i}', 'rank': rank, 'name': name, 'unit': unit, 'fmn': fmn, 'mobile_no': '',
            'direction': way, 'came_by': came_by, 'move_type': move, 'remark': remark,
            'reporting_date': f'{today - timedelta(days=ago):%d-%m-%Y}', 'reporting_time': time,
            'bed_no': f'{building}-{bed}' if bed else '',
            'expected_date': '' if until is None else f'{today + timedelta(days=until):%d-%m-%Y}'})
        if not ok:
            raise SystemExit(message)
        soldier = svc.find(f'DEMO-{i}')
        visit = svc.open_visit(soldier['id'])['id']
        if entered == 'arrival':
            svc.mark_entered(visit)             # before leaving, so the departure still waits
        if left_by:
            svc.mark_left(visit)
            done = svc.get_visits(soldier['id'])[0]
            svc.update_visit(visit, {k: done[k] for k in ('reporting_date', 'reporting_time', 'despatch_date', 'despatch_time')}
                             | {'mode_of_dispatch': left_by})
        if entered == 'all':
            svc.mark_entered(visit)
        if name == 'Demo Suresh Patil':
            svc.set_flag(soldier['id'], 'Unit is different in the Army software')
    return len(PEOPLE)


def remove() -> int:
    svc = SoldierService()
    people = _demo_people(svc)
    if people:
        create_backup()
    with svc.db._lock, svc.db._get_conn() as conn:
        for s in people:
            conn.execute('DELETE FROM visits WHERE soldier_id = ?', (s['id'],))
            conn.execute('DELETE FROM soldiers WHERE id = ?', (s['id'],))
    for s in people:
        if s['qr_code_path'] and os.path.isfile(s['qr_code_path']):
            os.remove(s['qr_code_path'])
    return len(people)


if __name__ == '__main__':
    if sys.argv[1:] == ['remove']:
        print(f"{remove()} demo people removed.")
    else:
        print(f"{n} demo people added." if (n := add()) else "The demo people are already there.")
