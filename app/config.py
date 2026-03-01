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

# Ensure directories exist
for _d in [DATA_DIR, BACKUP_DIR, QR_DIR]:
    os.makedirs(_d, exist_ok=True)

# ── Application Metadata ─────────────────────────────────────────────────────
APP_NAME = "Military Transit Camp Management System"
APP_VERSION = "1.0.0"
WINDOW_WIDTH = 1366
WINDOW_HEIGHT = 768
MIN_WIDTH = 1024
MIN_HEIGHT = 700

# ── Theme / Colors ────────────────────────────────────────────────────────────
COLORS = {
    'bg_primary':      '#1B2B1B',
    'bg_secondary':    '#243324',
    'bg_card':         '#2D3F2D',
    'bg_input':        '#1E2E1E',
    'accent':          '#C8A951',
    'accent_hover':    '#D4B96A',
    'text_primary':    '#F0EDE3',
    'text_secondary':  '#9DAF91',
    'success':         '#4CAF50',
    'warning':         '#FF9800',
    'error':           '#E53935',
    'info':            '#42A5F5',
    'border':          '#3A5A3A',
    'btn_primary':     '#4A6B2A',
    'btn_hover':       '#5C8236',
    'sidebar_bg':      '#162216',
    'sidebar_active':  '#2D5A1E',
    'header_bg':       '#0F1A0F',
    'table_row_alt':   '#253525',
    'table_header':    '#1A301A',
}

# ── Military Data ─────────────────────────────────────────────────────────────
RANKS = [
    'Sep', 'L/Nk', 'Nk', 'Hav', 'Nb Sub', 'Sub', 'Sub Maj',
    'Lt', 'Capt', 'Maj', 'Lt Col', 'Col', 'Brig',
    'Maj Gen', 'Lt Gen', 'Gen',
]

DISPATCH_MODES = ['Civ Flight', 'Charter', 'Airbus', 'Cvy']

# ── Default Admin ─────────────────────────────────────────────────────────────
DEFAULT_ADMIN_USER = 'admin'
DEFAULT_ADMIN_PASS = 'admin@123'

# ── Font Configuration ────────────────────────────────────────────────────────
FONT_FAMILY = 'Segoe UI'
FONT_SIZE_SM = 12
FONT_SIZE_MD = 14
FONT_SIZE_LG = 18
FONT_SIZE_XL = 24
FONT_SIZE_TITLE = 32
