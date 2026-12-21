"""
Printable pages: the daily report and the list of who is in camp.
"""
import os
from datetime import date, datetime

from PIL import Image, ImageDraw, ImageFont

from app.config import DATA_DIR
from app.services.soldier_service import SoldierService, bed_key, is_open
from app.utils.helpers import days_between, parse_date, short_date

OFFICERS = {'Lt', 'Capt', 'Maj', 'Lt Col', 'Col', 'Brig', 'Maj Gen', 'Lt Gen', 'Gen'}
JCOS = {'Nb Sub', 'Sub', 'Sub Maj'}

# A4 at 150 dots per inch
WIDTH, HEIGHT, MARGIN = 1240, 1754, 90


def daily_report(day: date) -> dict:
    """Strength and movements for one calendar day, midnight to midnight."""
    def arrived(v): return parse_date(v['reporting_date'])
    def left(v): return None if is_open(v) else parse_date(v['despatch_date'])

    svc = SoldierService()
    here = svc.db.visits_with_soldiers(     # anyone in camp at some point that day
        lambda v: arrived(v) and arrived(v) <= day and (is_open(v) or left(v) and left(v) >= day))
    closing = [v for v in here if left(v) is None or left(v) > day]
    total = svc.bed_total()
    used = {bed_key(v['bed_no']) for v in closing}
    return {
        'day': day,
        'opening': sum(arrived(v) < day for v in here),
        'arrived': [v for v in here if arrived(v) == day],
        'left': [v for v in here if left(v) == day],
        'closing': len(closing),
        'officers': sum(v['rank'] in OFFICERS for v in closing),
        'jcos': sum(v['rank'] in JCOS for v in closing),
        'others': sum(v['rank'] not in OFFICERS | JCOS for v in closing),
        'beds': f"{sum(str(n) not in used for n in range(1, total + 1))} of {total}" if total else '',
        'overdue': [v for v in closing if (expected := parse_date(v['expected_date'])) and expected < day],
    }


# ── Drawing ───────────────────────────────────────────────────────────────────

def _font(size, bold=False):
    for name in (('segoeuib.ttf', 'arialbd.ttf') if bold else ('segoeui.ttf', 'arial.ttf')):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            pass
    return ImageFont.load_default(size)


class _Pages:
    """Writes down the page and starts a new one when it is full."""

    def __init__(self, title, right):
        self.title, self.right = title, right
        self.images: list[Image.Image] = []
        self._new_page()

    def _new_page(self):
        self.images.append(Image.new('L', (WIDTH, HEIGHT), 255))
        self.draw = ImageDraw.Draw(self.images[-1])
        self.y = MARGIN
        self.text(MARGIN, self.title, 34, bold=True)
        self.draw.text((WIDTH - MARGIN, self.y + 8), self.right, 0, _font(26), anchor='ra')
        self.y += 56
        self.line(3)
        self.y += 24

    def text(self, x, text, size=22, bold=False, room=None):
        font, text = _font(size, bold), str(text)
        if room and font.getlength(text) > room:
            while text and font.getlength(text + '...') > room:
                text = text[:-1]
            text += '...'
        self.draw.text((x, self.y), text, 0, font)

    def line(self, thick=1):
        self.draw.line([(MARGIN, self.y), (WIDTH - MARGIN, self.y)], 0 if thick > 1 else 150, thick)

    def table(self, heading, columns, rows, empty):
        """columns: [(title, share of the width)]"""
        def titles():
            self.text(MARGIN, heading, 24, bold=True)
            self.y += 40
            if rows:
                for x, (title, _), room in zip(starts, columns, widths):
                    self.text(x, title, 18, room=room)
                self.y += 30
                self.line()
                self.y += 6
        shares = [share for _, share in columns]
        unit = (WIDTH - 2 * MARGIN) / sum(shares)
        starts = [MARGIN + unit * sum(shares[:i]) for i in range(len(shares))]
        widths = [unit * share - 12 for share in shares]
        if self.y > HEIGHT - MARGIN - 160:
            self._new_page()
        titles()
        if not rows:
            self.text(MARGIN, empty)
            self.y += 34
        for row in rows:
            if self.y > HEIGHT - MARGIN - 40:
                self._new_page()
                titles()
            for x, cell, room in zip(starts, row, widths):
                self.text(x, cell, room=room)
            self.y += 34
            self.line()
            self.y += 4
        self.y += 28

    def finish(self) -> list[Image.Image]:
        made = f"Made {datetime.now():%d %b %Y, %H:%M}"
        for n, page in enumerate(self.images, 1):
            draw = ImageDraw.Draw(page)
            draw.text((MARGIN, HEIGHT - 60), made, 0, _font(18))
            draw.text((WIDTH - MARGIN, HEIGHT - 60), f"Page {n} of {len(self.images)}", 0, _font(18), anchor='ra')
        return self.images


def report_pages(day: date) -> list[Image.Image]:
    r = daily_report(day)
    p = _Pages("Transit Camp daily report", f"{day:%d %b %Y}")
    figures = [("Opening strength", r['opening']), ("Arrived", len(r['arrived'])),
               ("Left", len(r['left'])), ("Closing strength", r['closing'])]
    make_up = [("Officers", r['officers']), ("JCOs", r['jcos']), ("Other ranks", r['others'])]
    if r['beds']:
        make_up.append(("Free beds", r['beds']))
    top = p.y
    for x, figure_list in ((MARGIN, figures), (WIDTH // 2 + 40, make_up)):
        p.y = top
        for label, value in figure_list:
            bold = label == "Closing strength"
            p.text(x, label, 24, bold)
            p.text(x + 270, value, 24, bold)
            p.y += 38
    p.y = top + 4 * 38 + 24
    who = [("Rank", 9), ("Name", 30), ("Unit", 18)]
    p.table("Arrived", [*who, ("Time", 9), ("Bed", 12)],
            [(v['rank'], v['name'], v['fmn'] or '', v['reporting_time'], v['bed_no'] or '') for v in r['arrived']],
            "Nobody arrived.")
    p.table("Left", [*who, ("Time", 9), ("Travelled by", 12)],
            [(v['rank'], v['name'], v['fmn'] or '', v['despatch_time'] or '', v['mode_of_dispatch'] or '')
             for v in r['left']], "Nobody left.")
    p.table("Overdue", [*who, ("Expected", 12), ("Bed", 9)],
            [(v['rank'], v['name'], v['fmn'] or '', short_date(v['expected_date']), v['bed_no'] or '')
             for v in r['overdue']], "Nobody is overdue.")
    return p.finish()


def in_camp_pages() -> list[Image.Image]:
    visits = SoldierService().in_camp()
    p = _Pages("In camp now", f"{datetime.now():%d %b %Y, %H:%M}")
    p.table(f"{len(visits)} in camp",
            [("Bed", 8), ("Rank", 9), ("Name", 30), ("Unit", 18), ("Arrived", 11), ("Days", 6), ("Expected to leave", 16)],
            [(v['bed_no'] or '', v['rank'], v['name'], v['fmn'] or '', short_date(v['reporting_date']),
              days_between(v['reporting_date']), short_date(v['expected_date'])) for v in visits],
            "Nobody is in camp.")
    return p.finish()


def save_pdf(pages: list[Image.Image], name: str) -> str:
    """Save in data/reports and return the path. The same name is replaced."""
    folder = os.path.join(DATA_DIR, 'reports')
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}.pdf")
    try:
        pages[0].save(path, save_all=True, append_images=pages[1:], resolution=150)
    except PermissionError:         # the last one is still open in a PDF reader
        path = os.path.join(folder, f"{name} {datetime.now():%H%M%S}.pdf")
        pages[0].save(path, save_all=True, append_images=pages[1:], resolution=150)
    return path
