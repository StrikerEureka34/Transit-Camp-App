"""
Application Configuration
Military Transit Camp Management System
"""
import os
import sys

# ── Base Paths ────────────────────────────────────────────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(BASE_DIR, 'data')
BACKUP_DIR = os.path.join(DATA_DIR, 'backups')
QR_DIR = os.path.join(DATA_DIR, 'qr_codes')
DB_PATH = os.path.join(DATA_DIR, 'transit_camp.db')
KEY_FILE = os.path.join(DATA_DIR, '.keyfile')
LOG_FILE = os.path.join(DATA_DIR, 'error_log.txt')
START_FILE = os.path.join(BASE_DIR, 'start.json')       # the package's beds and example people
GUIDE_FILE = os.path.join(BASE_DIR, *([] if getattr(sys, 'frozen', False) else ['docs']), 'User guide.pdf')
ICON_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon.ico')

# Ensure directories exist
for _d in [DATA_DIR, BACKUP_DIR, QR_DIR]:
    os.makedirs(_d, exist_ok=True)

# ── Application Metadata ─────────────────────────────────────────────────────
APP_NAME = "Military Transit Camp Management System"
APP_VERSION = "1.5.0"
WINDOW_WIDTH = 1366
WINDOW_HEIGHT = 768
MIN_WIDTH = 1024
MIN_HEIGHT = 700

# ── Look ──────────────────────────────────────────────────────────────────────
# (indoor, outdoor). Indoor is soft on the eyes; outdoor has the strongest contrast, for sunlight.
# CustomTkinter swaps the two by itself: indoor is its "light" mode, outdoor its "dark" mode.
# Green marks the main action, amber means due today, red means overdue or wrong.
COLORS = {
    'page':       ('#EDF0E8', '#FFFFFF'),
    'paper':      ('#F9FAF6', '#FFFFFF'),
    'ink':        ('#2B332D', '#000000'),
    'quiet':      ('#59645B', '#262626'),
    'line':       ('#D2D9CE', '#808080'),
    'line_dark':  ('#96A297', '#000000'),
    'green':      ('#437353', '#0A4520'),
    'green_dark': ('#365E43', '#052B13'),
    'on_green':   ('#FFFFFF', '#FFFFFF'),
    'bar':        ('#D3DED0', '#0A2414'),
    'bar_hover':  ('#C3D1BF', '#24452F'),
    'bar_text':   ('#2B332D', '#FFFFFF'),
    'hover':      ('#E1E7DC', '#D5E0D4'),
    'amber':      ('#80540A', '#5C3600'),
    'red':        ('#A2382C', '#8F0000'),
}
FONT_FAMILY = 'Segoe UI'
FONT_HEADING = 'Bahnschrift'    # both come with Windows 10 and 11

# ── Military Data ─────────────────────────────────────────────────────────────
RANKS = [
    'Sep', 'L/Nk', 'Nk', 'Hav', 'Nb Sub', 'Sub', 'Sub Maj',
    'Lt', 'Capt', 'Maj', 'Lt Col', 'Col', 'Brig',
    'Maj Gen', 'Lt Gen', 'Gen',
]

# Everyone who is not listed here is counted under "Other ranks"
OFFICERS = {'Lt', 'Capt', 'Maj', 'Lt Col', 'Col', 'Brig', 'Maj Gen', 'Lt Gen', 'Gen'}
JCOS = {'Nb Sub', 'Sub', 'Sub Maj'}

# Example camp, until an admin changes it in Admin > Beds. The first building fills up first.
BUILDINGS = [
    {'name': 'Barrack A', 'beds': 30, 'used_by': 'Other ranks'},
    {'name': 'Barrack B', 'beds': 30, 'used_by': 'Other ranks'},
    {'name': 'JCO barrack', 'beds': 10, 'used_by': 'JCOs'},
    {'name': 'Officers', 'beds': 10, 'used_by': 'Officers'},
]

DISPATCH_MODES = ['Civ Flight', 'CF', 'Charter', 'Airbus', 'Cvy']
DIRECTIONS = ['Down', 'Up']         # the two registers, and the two forms of the Army software
MOVE_TYPES = ['Posting', 'Leave', 'Duty', 'SD Relief']     # the Army software's words
# The choices on each paper register. The Down one has no Came by, so it offers every way.
CAME_BY = {'Down': DISPATCH_MODES, 'Up': ['Charter', 'CF']}
LEFT_BY = {'Down': ['Civ Flight', 'CF', 'Charter'], 'Up': ['Cvy']}
REMARKS = {'Down': ['Leave', 'TD', 'Course', 'Posting'], 'Up': ['Leave in', 'TD in', 'Posting in']}

# ── Default Admin ─────────────────────────────────────────────────────────────
DEFAULT_ADMIN_USER = 'admin'
DEFAULT_ADMIN_PASS = 'admin@123'
