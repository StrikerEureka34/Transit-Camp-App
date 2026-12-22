"""
Export to Excel, or to CSV files in a ZIP.
"""
import csv
import io
import os
import zipfile
from datetime import datetime

from app.config import DATA_DIR
from app.database.db_manager import DatabaseManager

SOLDIER_COLUMNS = {
    'System ID': 'system_id', 'Army No': 'army_no', 'Rank': 'rank', 'Name': 'name', 'Unit': 'unit', 'Fmn': 'fmn',
    'Identity Card No': 'identity_card_no', 'Mobile No': 'mobile_no', 'Total Visits': 'visit_count',
    'Registered On': 'created_at'}
VISIT_COLUMNS = {
    'System ID': 'system_id', 'Army No': 'army_no', 'Rank': 'rank', 'Name': 'name',
    'Down or Up': 'direction', 'Reporting Date': 'reporting_date', 'Reporting Time': 'reporting_time',
    'Came by': 'came_by', 'Type of move': 'move_type',
    'Expected To Leave': 'expected_date', 'Despatch Date': 'despatch_date', 'Despatch Time': 'despatch_time',
    'Stay Duration': 'stay_duration', 'Mode of Dispatch': 'mode_of_dispatch', 'Bed No': 'bed_no',
    'Remark': 'remark'}


class ExportService:
    def __init__(self):
        self.db = DatabaseManager.get_instance()
        self.export_dir = os.path.join(DATA_DIR, 'exports')
        os.makedirs(self.export_dir, exist_ok=True)

    def _tables(self, soldier_ids=None) -> dict[str, list[list]]:
        """{'soldiers': rows, 'visits': rows}, headings first. No ids means everyone."""
        soldiers, visits = [list(SOLDIER_COLUMNS)], [list(VISIT_COLUMNS)]
        for s in self.db.get_all_soldiers():
            if soldier_ids is not None and s['id'] not in soldier_ids:
                continue
            own = self.db.get_visits_for_soldier(s['id'])
            soldiers.append([{**s, 'visit_count': len(own)}[key] or '' for key in SOLDIER_COLUMNS.values()])
            visits += [[{**s, **v}[key] or '' for key in VISIT_COLUMNS.values()] for v in own]
        return {'soldiers': soldiers, 'visits': visits}

    def _path(self, ending: str) -> str:
        return os.path.join(self.export_dir, f"transit_camp_{datetime.now():%Y%m%d_%H%M%S}.{ending}")

    def export_zip(self, soldier_ids=None) -> str:
        path = self._path('zip')
        with zipfile.ZipFile(path, 'w', zipfile.ZIP_DEFLATED) as zf:
            for name, rows in self._tables(soldier_ids).items():
                text = io.StringIO(newline='')
                csv.writer(text).writerows(rows)
                zf.writestr(f"{name}.csv", text.getvalue().encode('utf-8-sig'))
        return path

    def export_excel(self) -> str:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        book = Workbook()
        book.remove(book.active)
        for name, rows in self._tables().items():
            sheet = book.create_sheet(name.capitalize())
            for row in rows:
                sheet.append(row)
            for cell in sheet[1]:
                cell.font = Font(bold=True)
            sheet.freeze_panes = 'A2'
            for column in sheet.columns:
                longest = max(len(str(c.value or '')) for c in column)
                sheet.column_dimensions[column[0].column_letter].width = min(longest + 3, 40)
        path = self._path('xlsx')
        book.save(path)
        return path
