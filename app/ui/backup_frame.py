"""
Backup and restore.
"""
import os
from datetime import date
from tkinter import filedialog

import customtkinter as ctk

from app.config import COLORS
from app.database import backup
from app.database.db_manager import DatabaseManager
from app.ui.components.styled_widgets import ConfirmDialog, MessageBox, Table, make_button, make_label, make_title


class BackupFrame(ctk.CTkFrame):
    def __init__(self, parent, app_controller):
        super().__init__(parent, fg_color='transparent')
        self.ctrl = app_controller
        make_title(self, "Backup").pack(anchor='w')
        make_label(self, "A backup holds every record and the key that opens them. Keep copies locked away.",
                   color=COLORS['quiet']).pack(anchor='w', pady=(0, 12))
        row = ctk.CTkFrame(self, fg_color='transparent')
        row.pack(anchor='w', pady=(0, 16))
        make_button(row, "Back up now", self._create, main=True, width=150).pack(side='left')
        make_button(row, "Copy to a CD", self.copy_to_cd, width=140).pack(side='left', padx=(10, 0))
        make_button(row, "Copy to a folder", self.copy_to_folder, width=150).pack(side='left', padx=10)
        make_button(row, "Restore from a file", self._restore_from_file, width=170).pack(side='left')
        self.table = Table(self, [("Made", 30), ("Size", 12)], buttons_width=210, empty="No backups yet.")
        self.table.pack(fill='both', expand=True)

    def _create(self):
        try:
            path = backup.create_backup()
        except (OSError, ValueError) as e:
            MessageBox(self.ctrl, "No backup was made", str(e))
            return
        DatabaseManager.get_instance().add_audit_log(
            self.ctrl.auth.user_id, self.ctrl.auth.username, 'BACKUP', os.path.basename(path))
        self.ctrl.notify("Backup made.")
        self.refresh()

    def copy_to_cd(self):
        drives = backup.cd_drives()
        if not drives:
            self.copy_to_folder("This laptop has no CD drive. Choose a folder")
            return
        self._copy(drives[0], cd=True)

    def copy_to_folder(self, title="Choose a folder"):
        folder = filedialog.askdirectory(title=title)
        if folder:
            self._copy(folder)

    def _copy(self, folder, cd=False):
        try:
            copy = backup.copy_backup_to(folder, cd)
        except (OSError, ValueError) as e:
            MessageBox(self.ctrl, "Not copied", str(e))
            return
        self.refresh()
        if not cd and os.path.splitdrive(os.path.abspath(folder))[0].upper() == os.path.splitdrive(backup.DATA_DIR)[0].upper():
            self.ctrl.notify("Copied, but to this laptop. It is lost with the laptop, so a CD is safer.")
            return
        DatabaseManager.get_instance().set_setting('last_copy', date.today().isoformat())
        if os.path.dirname(copy) == backup.CD_FOLDER:
            os.startfile(os.path.normpath(folder))
            self.ctrl.notify("Almost done. In the CD window, click Finish burning (under the three dots).", seconds=120)
        else:
            self.ctrl.notify("Backup copied. Lock it away.")

    def _restore_from_file(self):
        path = filedialog.askopenfilename(title="Choose a backup", filetypes=[("Backup", "*.zip")])
        if path:
            self._ask_restore(path)

    def _ask_restore(self, path):
        ConfirmDialog(self.ctrl, "Restore", f"Replace all records with {os.path.basename(path)}?\n"
                      "Anything added since then will be gone.", lambda: self._do_restore(path),
                      yes="Restore", no="Cancel")

    def _do_restore(self, path):
        DatabaseManager.get_instance().close()   # reopens by itself if the restore fails
        try:
            backup.restore_backup(path)
        except Exception as e:
            MessageBox(self.ctrl, "Not restored", str(e))
            return
        self.ctrl.restart_after_restore()

    def _ask_delete(self, path):
        def delete():
            try:
                backup.delete_backup(path)
            except OSError as e:
                MessageBox(self.ctrl, "Not deleted", str(e))
            self.refresh()
        ConfirmDialog(self.ctrl, "Delete", f"Delete {os.path.basename(path)}?", delete, yes="Delete", no="Cancel")

    def refresh(self):
        self.table.show([{
            'cells': [b['date'], b['size']],
            'buttons': [("Restore", lambda p=b['path']: self._ask_restore(p)),
                        ("Delete", lambda p=b['path']: self._ask_delete(p))],
        } for b in backup.list_backups()])
