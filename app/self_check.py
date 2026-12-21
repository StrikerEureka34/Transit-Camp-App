"""
Runs the main jobs once in an empty copy of the app:  "Transit Camp.exe" --check
build_zip.py does this with the finished program, because parts missing from a package
only show up when they are used. Exit code 0 means everything worked.
"""
import os


def run() -> int:
    from app.config import DB_PATH
    if os.path.exists(DB_PATH):
        return 2            # never on real records

    from app.database import backup
    from app.services.auth_service import AuthService
    from app.services.export_service import ExportService
    from app.services.qr_service import QRService
    from app.services.report_service import in_camp_pages, report_pages, save_pdf
    from app.services.soldier_service import SoldierService
    from app.ui.app_window import AppWindow
    from app.utils.helpers import get_date_str, get_time_str
    from datetime import date

    app = AppWindow()       # first, so an empty camp starts at "Choose a password"
    assert list(app.frames) == ['new_password']
    AuthService().db.set_setting('checked', 'yes')
    app.frames['new_password'].first.insert(0, 'check-pass-1')
    app.frames['new_password'].second.insert(0, 'check-pass-1')
    app.frames['new_password']._save()

    svc = SoldierService()
    ok, message, system_id = svc.register_soldier({
        'army_no': '1A', 'rank': 'Sep', 'name': 'Check', 'bed_no': 'Barrack A-1',
        'reporting_date': get_date_str(), 'reporting_time': get_time_str()})
    assert ok, message
    label = svc.get_soldier_by_system_id(system_id)['qr_code_path']
    files = [label, QRService.print_path(label), save_pdf(report_pages(date.today(), detailed=True), 'check'),
             save_pdf(in_camp_pages(), 'check list'), ExportService().export_excel(), ExportService().export_zip(),
             backup.create_backup()]
    assert all(os.path.getsize(f) > 500 for f in files), files

    for name in list(app.frames):
        if name == 'detail':
            app.show_soldier_detail(system_id)
        elif name != 'arrival':
            app.show_frame(name)
        app.update()
    svc.db.close()
    backup.restore_backup(files[-1])
    app.destroy()
    return 0
