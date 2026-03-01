"""
Backup & Restore frame.
"""
import os
import customtkinter as ctk
from tkinter import filedialog

from app.config import COLORS, FONT_FAMILY, FONT_SIZE_MD, FONT_SIZE_LG, FONT_SIZE_XL
from app.ui.components.styled_widgets import (
    make_label, make_button, CardFrame, MessageBox, ConfirmDialog,
)


class BackupFrame(ctk.CTkFrame):
    """Backup and restore database operations."""

    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color=COLORS['bg_primary'])
        self.ctrl = app_controller
        self._build_ui()

    def _build_ui(self):
        # Header
        header = ctk.CTkFrame(self, fg_color=COLORS['header_bg'], corner_radius=0, height=65)
        header.pack(fill='x')
        header.pack_propagate(False)
        make_label(header, "BACKUP & RESTORE", size=FONT_SIZE_XL, bold=True,
                   color=COLORS['accent']).pack(side='left', padx=25, pady=12)

        body = ctk.CTkFrame(self, fg_color='transparent')
        body.pack(fill='both', expand=True, padx=20, pady=15)

        # ── Backup Section ────────────────────────────────────────────────
        backup_card = CardFrame(body)
        backup_card.pack(fill='x', pady=(0, 15))

        make_label(backup_card, "Create Backup", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=20, pady=(15, 5))
        make_label(backup_card, "Creates a compressed backup of the database and encryption key.",
                   size=13, color=COLORS['text_secondary']).pack(anchor='w', padx=20, pady=(0, 10))
        make_button(backup_card, "💾  Create Backup Now",
                    command=self._create_backup, width=250,
                    color=COLORS['success']).pack(anchor='w', padx=20, pady=(0, 15))

        # ── Export Section ──────────────────────────────────────────────────
        export_card = CardFrame(body)
        export_card.pack(fill='x', pady=(0, 15))

        make_label(export_card, "Export Data", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=20, pady=(15, 5))
        make_label(export_card,
                   "Export all soldiers and visit records as CSV files bundled in a ZIP.",
                   size=13, color=COLORS['text_secondary']).pack(anchor='w', padx=20, pady=(0, 10))

        export_btns = ctk.CTkFrame(export_card, fg_color='transparent')
        export_btns.pack(anchor='w', padx=20, pady=(0, 15))

        make_button(export_btns, "📦  Export All (ZIP)",
                    command=self._export_zip, width=220,
                    color=COLORS['info']).pack(side='left', padx=(0, 10))
        make_button(export_btns, "📄  Export Excel",
                    command=self._export_excel, width=180,
                    color=COLORS['accent']).pack(side='left', padx=(0, 10))

        # ── Restore Section ───────────────────────────────────────────────
        restore_card = CardFrame(body)
        restore_card.pack(fill='x', pady=(0, 15))

        make_label(restore_card, "Restore from Backup", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', padx=20, pady=(15, 5))
        make_label(restore_card,
                   "⚠ Restoring will replace all current data. This cannot be undone.",
                   size=13, color=COLORS['warning']).pack(anchor='w', padx=20, pady=(0, 10))

        restore_btns = ctk.CTkFrame(restore_card, fg_color='transparent')
        restore_btns.pack(anchor='w', padx=20, pady=(0, 15))

        make_button(restore_btns, "📂  Restore from File...",
                    command=self._restore_from_file, width=250,
                    color=COLORS['warning']).pack(side='left', padx=(0, 10))

        # ── Existing Backups ──────────────────────────────────────────────
        make_label(body, "Available Backups", size=FONT_SIZE_LG, bold=True,
                   color=COLORS['accent']).pack(anchor='w', pady=(5, 5))

        self.backup_list = ctk.CTkScrollableFrame(body, fg_color=COLORS['bg_card'],
                                                   corner_radius=10, height=250,
                                                   border_width=1,
                                                   border_color=COLORS['border'])
        self.backup_list.pack(fill='both', expand=True)

    # ── Actions ───────────────────────────────────────────────────────────

    def _create_backup(self):
        try:
            from app.database.backup import create_backup
            path = create_backup()
            from app.database.db_manager import DatabaseManager
            db = DatabaseManager.get_instance()
            db.add_audit_log(self.ctrl.auth.user_id, self.ctrl.auth.username,
                             'BACKUP', f"Backup created: {os.path.basename(path)}")
            MessageBox(self.winfo_toplevel(), "Backup Created",
                       f"Backup saved to:\n{path}", msg_type='success')
            self._refresh_backup_list()
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Backup Error", str(e), msg_type='error')

    def _export_zip(self):
        """Export all data as ZIP with CSVs."""
        try:
            from app.services.export_service import ExportService
            exp = ExportService()
            path = exp.export_all_zip()
            MessageBox(self.winfo_toplevel(), "Export Complete",
                       f"All data exported to:\n{os.path.basename(path)}\n\n"
                       f"Location: {os.path.dirname(path)}",
                       msg_type='success')
            from app.utils.helpers import open_file_external
            open_file_external(os.path.dirname(path))
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Export Error", str(e), msg_type='error')

    def _export_excel(self):
        """Export all data as Excel workbook."""
        try:
            from app.services.export_service import ExportService
            exp = ExportService()
            path = exp.export_soldiers_excel()
            MessageBox(self.winfo_toplevel(), "Export Complete",
                       f"Excel exported to:\n{os.path.basename(path)}\n\n"
                       f"Location: {os.path.dirname(path)}",
                       msg_type='success')
            from app.utils.helpers import open_file_external
            open_file_external(os.path.dirname(path))
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Export Error", str(e), msg_type='error')

    def _restore_from_file(self):
        path = filedialog.askopenfilename(
            title="Select Backup File",
            filetypes=[("ZIP files", "*.zip")],
        )
        if not path:
            return
        ConfirmDialog(
            self.winfo_toplevel(),
            title="Confirm Restore",
            message="This will replace ALL current data.\nAre you sure?",
            on_confirm=lambda: self._do_restore(path),
        )

    def _do_restore(self, path: str):
        try:
            from app.database.db_manager import DatabaseManager
            from app.database.backup import restore_backup
            db = DatabaseManager.get_instance()
            db.close()
            restore_backup(path)
            # Need to reinitialise everything
            DatabaseManager._instance = None
            from app.utils.encryption import EncryptionManager
            EncryptionManager._instance = None
            MessageBox(self.winfo_toplevel(), "Restore Complete",
                       "Database restored. Please restart the application.",
                       msg_type='success')
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Restore Error", str(e), msg_type='error')

    def _restore_listed(self, path: str):
        ConfirmDialog(
            self.winfo_toplevel(),
            title="Confirm Restore",
            message=f"Restore from {os.path.basename(path)}?\nThis will replace ALL current data.",
            on_confirm=lambda: self._do_restore(path),
        )

    def _delete_backup(self, path: str):
        ConfirmDialog(
            self.winfo_toplevel(),
            title="Delete Backup",
            message=f"Delete {os.path.basename(path)}?",
            on_confirm=lambda: self._do_delete(path),
        )

    def _do_delete(self, path: str):
        try:
            from app.database.backup import delete_backup
            delete_backup(path)
            self._refresh_backup_list()
        except Exception as e:
            MessageBox(self.winfo_toplevel(), "Error", str(e), msg_type='error')

    def _refresh_backup_list(self):
        for w in self.backup_list.winfo_children():
            w.destroy()

        from app.database.backup import list_backups
        backups = list_backups()

        if not backups:
            make_label(self.backup_list, "No backups found.",
                       color=COLORS['text_secondary']).pack(pady=20)
            return

        for idx, b in enumerate(backups):
            bg = COLORS['table_row_alt'] if idx % 2 == 0 else COLORS['bg_card']
            row = ctk.CTkFrame(self.backup_list, fg_color=bg, height=42, corner_radius=0)
            row.pack(fill='x', pady=1)
            row.pack_propagate(False)

            make_label(row, b['name'], size=12).pack(side='left', padx=15)
            make_label(row, b['size'], size=12,
                       color=COLORS['text_secondary']).pack(side='left', padx=15)

            p = b['path']
            ctk.CTkButton(
                row, text="Restore", width=80, height=30,
                font=ctk.CTkFont(size=11), corner_radius=5,
                fg_color=COLORS['warning'],
                command=lambda _p=p: self._restore_listed(_p),
            ).pack(side='right', padx=5)

            ctk.CTkButton(
                row, text="Delete", width=70, height=30,
                font=ctk.CTkFont(size=11), corner_radius=5,
                fg_color=COLORS['error'],
                command=lambda _p=p: self._delete_backup(_p),
            ).pack(side='right', padx=5)

    def refresh(self):
        self._refresh_backup_list()
