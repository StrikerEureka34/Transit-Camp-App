"""
Five made-up people for showing the app. Close the app first.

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

# rank, name, unit, days since arrival, days until expected to leave (None: not set)
PEOPLE = [
    ('Maj', 'Demo Arjun Rathore', '21 Corps', 3, -1),
    ('Sub', 'Demo Harpal Singh', '9 Mtn Bde', 1, 0),
    ('Hav', 'Demo Ram Kumar', '7 Div', 2, 3),
    ('Nk', 'Demo Suresh Patil', '14 Inf Div', 0, None),
    ('Sep', 'Demo Imran Khan', '12 JAK LI', 6, 0),      # has already left today
]


def _demo_people(svc) -> list[dict]:
    return [s for s in svc.get_all() if normalise_army_no(s['army_no']).startswith('DEMO')]


def add() -> int:
    svc, today = SoldierService(), date.today()
    if _demo_people(svc):
        return 0
    create_backup()
    for i, (rank, name, unit, ago, until) in enumerate(PEOPLE, 1):
        building, bed = suggest_bed(svc.beds(), rank)
        ok, message, _ = svc.register_soldier({
            'army_no': f'DEMO-{i}', 'rank': rank, 'name': name, 'fmn': unit, 'mobile_no': '',
            'reporting_date': f'{today - timedelta(days=ago):%d-%m-%Y}', 'reporting_time': '00:00',
            'bed_no': f'{building}-{bed}' if bed else '',
            'expected_date': '' if until is None else f'{today + timedelta(days=until):%d-%m-%Y}'})
        if not ok:
            raise SystemExit(message)
    svc.mark_left(svc.open_visit(svc.find('DEMO-5')['id'])['id'])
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
