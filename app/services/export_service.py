"""
Data export service – CSV, Excel, and ZIP bundle.
"""
import csv
import os
import zipfile
from datetime import datetime

from app.config import DATA_DIR
from app.database.db_manager import DatabaseManager


class ExportService:
    """Export soldier and visit data to CSV / Excel."""

    def __init__(self):
        self.db = DatabaseManager.get_instance()
        self.export_dir = os.path.join(DATA_DIR, 'exports')
        os.makedirs(self.export_dir, exist_ok=True)

    # ── CSV ───────────────────────────────────────────────────────────────

    def export_soldiers_csv(self) -> str:
        """Export all soldiers + their latest visit info to CSV. Returns file path."""
        soldiers = self.db.get_all_soldiers()
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        path = os.path.join(self.export_dir, f"soldiers_{ts}.csv")

        headers = [
            'System ID', 'Army No', 'Rank', 'Name', 'Fmn',
            'Identity Card No', 'Mobile No', 'Total Visits', 'Registered On',
        ]

        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for s in soldiers:
                visits = self.db.get_visits_for_soldier(s['id'])
                writer.writerow([
                    s.get('system_id', ''),
                    s.get('army_no', ''),
                    s.get('rank', ''),
                    s.get('name', ''),
                    s.get('fmn', ''),
                    s.get('identity_card_no', ''),
                    s.get('mobile_no', ''),
                    len(visits),
                    s.get('created_at', ''),
                ])
        return path

    def export_visits_csv(self) -> str:
        """Export all visits with soldier info to CSV."""
        soldiers = self.db.get_all_soldiers()
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        path = os.path.join(self.export_dir, f"visits_{ts}.csv")

        headers = [
            'System ID', 'Army No', 'Rank', 'Name',
            'Reporting Date', 'Reporting Time',
            'Despatch Date', 'Despatch Time',
            'Stay Duration', 'Mode of Dispatch', 'Bed No', 'Remark',
        ]

        with open(path, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            for s in soldiers:
                visits = self.db.get_visits_for_soldier(s['id'])
                for v in visits:
                    writer.writerow([
                        s.get('system_id', ''),
                        s.get('army_no', ''),
                        s.get('rank', ''),
                        s.get('name', ''),
                        v.get('reporting_date', ''),
                        v.get('reporting_time', ''),
                        v.get('despatch_date', ''),
                        v.get('despatch_time', ''),
                        v.get('stay_duration', ''),
                        v.get('mode_of_dispatch', ''),
                        v.get('bed_no', ''),
                        v.get('remark', ''),
                    ])
        return path

    # ── Excel ─────────────────────────────────────────────────────────────

    def export_soldiers_excel(self) -> str:
        """Export all soldiers to an Excel workbook. Returns file path."""
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment, Border, Side

        soldiers = self.db.get_all_soldiers()
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        path = os.path.join(self.export_dir, f"soldiers_{ts}.xlsx")

        wb = Workbook()

        # ── Sheet 1: Soldiers ──
        ws = wb.active
        ws.title = "Soldiers"

        headers = [
            'System ID', 'Army No', 'Rank', 'Name', 'Fmn',
            'Identity Card No', 'Mobile No', 'Total Visits', 'Registered On',
        ]

        header_font = Font(bold=True, color='FFFFFF', size=11)
        header_fill = PatternFill(start_color='2D5A1E', end_color='2D5A1E', fill_type='solid')
        thin_border = Border(
            left=Side(style='thin'), right=Side(style='thin'),
            top=Side(style='thin'), bottom=Side(style='thin'),
        )

        for col, h in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
            cell.border = thin_border

        for row_idx, s in enumerate(soldiers, 2):
            visits = self.db.get_visits_for_soldier(s['id'])
            values = [
                s.get('system_id', ''), s.get('army_no', ''),
                s.get('rank', ''), s.get('name', ''), s.get('fmn', ''),
                s.get('identity_card_no', ''), s.get('mobile_no', ''),
                len(visits), s.get('created_at', ''),
            ]
            for col, val in enumerate(values, 1):
                cell = ws.cell(row=row_idx, column=col, value=val)
                cell.border = thin_border

        # Auto-width
        for col in ws.columns:
            max_len = max((len(str(c.value or '')) for c in col), default=10)
            ws.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

        # ── Sheet 2: Visits ──
        ws2 = wb.create_sheet("Visits")
        visit_headers = [
            'System ID', 'Army No', 'Rank', 'Name',
            'Reporting Date', 'Reporting Time',
            'Despatch Date', 'Despatch Time',
            'Stay Duration', 'Mode of Dispatch', 'Bed No', 'Remark',
        ]

        for col, h in enumerate(visit_headers, 1):
            cell = ws2.cell(row=1, column=col, value=h)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal='center')
            cell.border = thin_border

        r = 2
        for s in soldiers:
            visits = self.db.get_visits_for_soldier(s['id'])
            for v in visits:
                vals = [
                    s.get('system_id', ''), s.get('army_no', ''),
                    s.get('rank', ''), s.get('name', ''),
                    v.get('reporting_date', ''), v.get('reporting_time', ''),
                    v.get('despatch_date', ''), v.get('despatch_time', ''),
                    v.get('stay_duration', ''), v.get('mode_of_dispatch', ''),
                    v.get('bed_no', ''), v.get('remark', ''),
                ]
                for col, val in enumerate(vals, 1):
                    cell = ws2.cell(row=r, column=col, value=val)
                    cell.border = thin_border
                r += 1

        for col in ws2.columns:
            max_len = max((len(str(c.value or '')) for c in col), default=10)
            ws2.column_dimensions[col[0].column_letter].width = min(max_len + 4, 40)

        wb.save(path)
        return path

    # ── ZIP Bundle ────────────────────────────────────────────────────────

    def export_all_zip(self) -> str:
        """Export soldiers CSV + visits CSV in a single ZIP. Returns zip path."""
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        zip_path = os.path.join(self.export_dir, f"transit_camp_export_{ts}.zip")

        soldiers_csv = self.export_soldiers_csv()
        visits_csv = self.export_visits_csv()

        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(soldiers_csv, os.path.basename(soldiers_csv))
            zf.write(visits_csv, os.path.basename(visits_csv))

        # Clean up the loose CSVs (they're now inside the zip)
        try:
            os.remove(soldiers_csv)
            os.remove(visits_csv)
        except OSError:
            pass

        return zip_path

    def export_selected_zip(self, soldier_ids: list[int]) -> str:
        """Export selected soldiers and their visits as a ZIP with two CSVs.
        *soldier_ids* is a list of soldier primary-key ``id``s.
        """
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        zip_path = os.path.join(self.export_dir, f"selected_export_{ts}.zip")

        soldiers_csv = os.path.join(self.export_dir, f"soldiers_{ts}.csv")
        visits_csv = os.path.join(self.export_dir, f"visits_{ts}.csv")

        all_soldiers = self.db.get_all_soldiers()
        selected = [s for s in all_soldiers if s['id'] in soldier_ids]

        # Soldiers CSV
        s_headers = [
            'System ID', 'Army No', 'Rank', 'Name', 'Fmn',
            'Identity Card No', 'Mobile No', 'Total Visits', 'Registered On',
        ]
        with open(soldiers_csv, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(s_headers)
            for s in selected:
                visits = self.db.get_visits_for_soldier(s['id'])
                writer.writerow([
                    s.get('system_id', ''), s.get('army_no', ''),
                    s.get('rank', ''), s.get('name', ''), s.get('fmn', ''),
                    s.get('identity_card_no', ''), s.get('mobile_no', ''),
                    len(visits), s.get('created_at', ''),
                ])

        # Visits CSV
        v_headers = [
            'System ID', 'Army No', 'Rank', 'Name',
            'Reporting Date', 'Reporting Time',
            'Despatch Date', 'Despatch Time',
            'Stay Duration', 'Mode of Dispatch', 'Bed No', 'Remark',
        ]
        with open(visits_csv, 'w', newline='', encoding='utf-8-sig') as f:
            writer = csv.writer(f)
            writer.writerow(v_headers)
            for s in selected:
                visits = self.db.get_visits_for_soldier(s['id'])
                for v in visits:
                    writer.writerow([
                        s.get('system_id', ''), s.get('army_no', ''),
                        s.get('rank', ''), s.get('name', ''),
                        v.get('reporting_date', ''), v.get('reporting_time', ''),
                        v.get('despatch_date', ''), v.get('despatch_time', ''),
                        v.get('stay_duration', ''), v.get('mode_of_dispatch', ''),
                        v.get('bed_no', ''), v.get('remark', ''),
                    ])

        with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.write(soldiers_csv, os.path.basename(soldiers_csv))
            zf.write(visits_csv, os.path.basename(visits_csv))

        try:
            os.remove(soldiers_csv)
            os.remove(visits_csv)
        except OSError:
            pass

        return zip_path
