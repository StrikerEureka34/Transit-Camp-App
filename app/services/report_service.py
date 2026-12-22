"""
Printable pages: the daily report and the list of who is in camp.
"""
import os
from datetime import date, datetime
from functools import cache

from PIL import Image, ImageDraw, ImageFont

from app.config import DATA_DIR
from app.services.soldier_service import SoldierService, is_open, rank_group
from app.utils.helpers import days_between, parse_date, short_date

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
    opening = [v for v in here if arrived(v) < day]
    return {
        'day': day,
        'opening': opening,
        'arrived': [v for v in here if arrived(v) == day],
        'left': [v for v in here if left(v) == day],
        'closing': closing,
        'buildings': svc.beds(visits=closing)['buildings'],
        'overdue': [v for v in closing if (expected := parse_date(v['expected_date'])) and expected < day],
    }


# ── Drawing ───────────────────────────────────────────────────────────────────

@cache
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

    def table(self, heading, columns, rows, empty, size=22, bold_last=False):
        """columns: [(title, share of the width)]"""
        def titles(more=''):
            self.text(MARGIN, heading + more, 24, bold=True)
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
        for n, row in enumerate(rows, 1):
            if self.y > HEIGHT - MARGIN - 40:
                self._new_page()
                titles(', continued')
            for x, cell, room in zip(starts, row, widths):
                self.text(x, cell, size, bold=bold_last and n == len(rows), room=room)
            self.y += size + 12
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


def strength_rows(r: dict) -> list[list]:
    """Opening, arrived, left and closing for each group, then the total."""
    parts = [r[key] for key in ('opening', 'arrived', 'left', 'closing')]
    rows = [[group, *(sum(rank_group(v['rank']) == group for v in part) for part in parts)]
            for group in ('Officers', 'JCOs', 'Other ranks')]
    return [*rows, ['Total', *(len(part) for part in parts)]]


def report_pages(day: date, detailed: bool = False) -> list[Image.Image]:
    """Overview: the numbers, on one page. Detailed: the same, then every name."""
    r = daily_report(day)
    p = _Pages("Transit Camp daily report", f"{day:%d %b %Y}")
    p.table("Strength", [("", 20), ("Opening", 12), ("Arrived", 12), ("Left", 12), ("Closing", 12)],
            strength_rows(r), "", size=30, bold_last=True)
    p.table("Beds", [("Building", 20), ("For", 18), ("Beds", 10), ("In use", 10), ("Free", 10)],
            [(b['name'], b['used_by'], b['beds'], b['beds'] - len(b['free']), len(b['free'])) for b in r['buildings']],
            "No buildings listed.", size=26)
    who = [("Rank", 9), ("Name", 28), ("Unit", 17)]

    def names(visits, *last):
        return [(v['rank'], v['name'], v['unit'] or '', *(show(v) for show in last)) for v in visits]

    def bed(v): return v['bed_no'] or ''
    overdue = r['overdue'] if detailed else r['overdue'][:10]       # the overview stays on one page
    more = "" if len(overdue) == len(r['overdue']) else ", first 10 shown"
    p.table(f"Overdue: {len(r['overdue'])}{more}", [*who, ("Expected", 11), ("Bed", 15)],
            names(overdue, lambda v: short_date(v['expected_date']), bed), "Nobody is overdue.")
    if detailed:
        p.table(f"Arrived: {len(r['arrived'])}", [*who, ("Time", 11), ("Bed", 15)],
                names(r['arrived'], lambda v: v['reporting_time'], bed), "Nobody arrived.")
        p.table(f"Left: {len(r['left'])}", [*who, ("Time", 11), ("Travelled by", 15)],
                names(r['left'], lambda v: v['despatch_time'] or '', lambda v: v['mode_of_dispatch'] or ''), "Nobody left.")
        p.table(f"In camp at the end of the day: {len(r['closing'])}", [*who, ("Arrived", 11), ("Bed", 15)],
                names(r['closing'], lambda v: short_date(v['reporting_date']), bed), "Nobody was in camp.")
    return p.finish()


def in_camp_pages(visits: list[dict] | None = None, showing: str = '') -> list[Image.Image]:
    """Everyone in camp, or only the visits given, with a word on which ones they are."""
    if visits is None:
        visits = SoldierService().in_camp()
    p = _Pages("In camp now", f"{datetime.now():%d %b %Y, %H:%M}")
    p.table(f"{showing}: {len(visits)}" if showing else f"{len(visits)} in camp",
            [("Bed", 15), ("Rank", 9), ("Name", 28), ("Unit", 17), ("Arrived", 10), ("Days", 6), ("Expected to leave", 15)],
            [(v['bed_no'] or '', v['rank'], v['name'], v['unit'] or '', short_date(v['reporting_date']),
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
