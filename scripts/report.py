"""Printable, linked weekly briefing and a seven-day rolling archive."""
from collections import Counter
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path
from urllib.parse import quote, urlencode

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

WIDTH, HEIGHT = A4
INK = "#101618"
SOFT = "#556368"
LIGHT = "#EDF2F1"
GREEN = "#38751B"
LIME = "#B5FA45"
FONT_DIR = Path("/usr/share/fonts/truetype/dejavu")


def gain(project, days):
    return sum(project["history"][-days:])


def is_rising(project, day):
    return (project["stars"] < 1000 and gain(project, 7) >= 10
            and project["created"] > str(day - timedelta(days=180)))


def qr_code(url, size):
    qr = QrCodeWidget(url)
    _, _, width, height = qr.getBounds()
    drawing = Drawing(size, size, transform=[size / width, 0, 0, size / height, 0, 0])
    drawing.add(qr)
    return drawing


class Briefing:
    def __init__(self, site, dashboard, day):
        for name, file in [("Regular", "DejaVuSans"), ("Bold", "DejaVuSans-Bold")]:
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / (file + ".ttf"))))
        self.output = BytesIO()
        self.canvas = Canvas(self.output, pagesize=A4, invariant=True, pageCompression=1)
        self.canvas.setDateFormatter(lambda *_: day.strftime("D:%Y%m%d000000Z"))
        self.canvas.setAuthor("Trending Robotics")
        self.canvas.setSubject("Weekly GitHub activity, research papers and releases in open-source robotics")
        self.canvas.setTitle(f"Trending Robotics | Weekly report | {day}")
        self.dashboard = dashboard
        self.site = site
        self.day = day
        self.start = day - timedelta(days=7)
        self.end = day - timedelta(days=1)
        self.period = f"{self.start:%d %b %Y} – {self.end:%d %b %Y} UTC"

    def text(self, x, y, value, size=10, color=INK, bold=False, right=False, width=None, url=None):
        font = "Bold" if bold else "Regular"
        value = " ".join(str(value).split())
        if width and pdfmetrics.stringWidth(value, font, size) > width:
            while value and pdfmetrics.stringWidth(value + "…", font, size) > width:
                value = value[:-1]
            value += "…"
        length = pdfmetrics.stringWidth(value, font, size)
        if right:
            x -= length
        self.canvas.setFillColor(HexColor(color))
        self.canvas.setFont(font, size)
        self.canvas.drawString(x, HEIGHT - y, value)
        if url:
            self.canvas.linkURL(url, (x, HEIGHT-y-3, x+length, HEIGHT-y+size), relative=0)

    def block(self, x, y, w, h, color):
        self.canvas.setFillColor(HexColor(color))
        self.canvas.rect(x, HEIGHT-y-h, w, h, fill=1, stroke=0)

    def cover(self):
        self.block(0, 0, WIDTH, HEIGHT, "#090E10")
        self.canvas.drawImage(str(self.site / "assets/studio.jpg"), 0, HEIGHT-638,
                              width=WIDTH, height=WIDTH*924/1440)
        self.text(38, 58, "TRENDING  /  ROBOTICS", 12, LIME, True)
        self.text(555, 58, f"ISSUED   {self.day:%d %b %Y}".upper(), 9, "#C5CFCD", right=True)
        self.text(36, 133, "Open-source robotics", 39, "#FFFFFF", True)
        self.text(36, 189, "Weekly report", 43, LIME, True)
        self.text(39, 229, self.period, 14, "#CFD9D7")
        self.block(39, 666, 515, 1, "#465250")
        self.text(39, 704, "PROJECTS     /     RESEARCH     /     RELEASES", 10, LIME, True)
        self.text(39, 745, "Explore Trending Robotics ↗", 15, "#FFFFFF", True, url=self.dashboard)
        self.text(39, 766, "Compare projects and track daily rankings.", 10, "#B3C0C0")
        self.block(470, 692, 84, 84, "#FFFFFF")
        renderPDF.draw(qr_code(self.dashboard, 84), self.canvas, 470, HEIGHT-776)
        self.canvas.linkURL(self.dashboard, (470, HEIGHT-776, 554, HEIGHT-692))

    def page(self, title, subtitle):
        self.canvas.showPage()
        self.block(40, 36, 7, 12, GREEN)
        self.text(54, 46, "TRENDING ROBOTICS", 9, GREEN, True, url=self.dashboard)
        self.text(555, 46, self.period, 8.5, SOFT, right=True)
        self.text(39, 101, title, 26, bold=True)
        self.text(40, 124, subtitle, 9.3, SOFT)
        self.block(40, 786, 515, 1, "#CBD6D4")
        self.text(40, 805, "Open interactive dashboard ↗", 8, GREEN, url=self.dashboard)
        self.text(555, 805, f"{self.canvas.getPageNumber():02}", 9, SOFT, right=True)

    def chart(self, values, y, height, color=GREEN):
        peak = max(1, max(values))
        for i in range(5):
            self.block(72, y + height * i / 4, 480, .6, "#DCE3E0")
            self.text(66, y + height * i / 4 + 3, f"{peak * (4-i) / 4:,.0f}", 8, SOFT, right=True)
        points = [(72 + i * 480 / 29, HEIGHT-y-height + value / peak * height)
                  for i, value in enumerate(values)]
        self.canvas.setStrokeColor(HexColor(color))
        self.canvas.setLineWidth(1.85)
        path = self.canvas.beginPath()
        path.moveTo(*points[0])
        for point in points[1:]:
            path.lineTo(*point)
        self.canvas.drawPath(path)
        for i in (0, 7, 14, 21, 29):
            label = self.day - timedelta(days=30-i)
            self.text(points[i][0] - 12, y+height+16, f"{label:%d %b}", 8, SOFT)

    def overview(self, projects, rising):
        self.page("Week in review", "Public GitHub star events across the current sample of robotics repositories.")
        series = [sum(values) for values in zip(*(p["history"] for p in projects))]
        total = sum(series[-7:])
        previous = sum(series[-14:-7])
        for i, (label, value) in enumerate([("Repositories", len(projects)), ("New stars", total),
                                               ("Rising projects", len(rising))]):
            x = 40 + 175*i
            self.block(x, 154, 165, 85, LIGHT)
            self.text(x+13, 180, label, 9, SOFT)
            self.text(x+13, 218, f"{value:,}", 23, GREEN, True)
        self.text(40, 282, "New stars per day", 15, bold=True)
        self.text(555, 282, "30 complete days", 9, SOFT, right=True)
        self.chart(series, 308, 171)
        self.text(40, 551, "Weekly signals", 15, bold=True)
        leader = projects[0]
        peak = self.start + timedelta(days=series[-7:].index(max(series[-7:])))
        lines = [
            f'{leader["name"]} led the week with {gain(leader, 7):,} new stars.',
            f'The busiest day was {peak:%d %B}, with {max(series[-7:]):,} star events.',
            f'The previous week had {previous:,} events. The change was {total-previous:+,}.',
        ]
        for i, line in enumerate(lines):
            self.text(40, 579+i*22, line, 10, width=515)
        self.block(40, 659, 515, 86, LIGHT)
        self.text(52, 681, "Reading the data", 10, bold=True)
        self.text(52, 701, "Periods use complete UTC days. New stars count public events, including any later removed.", 8.8)
        self.text(52, 719, "GitHub supplies total stars at collection. ClickHouse supplies star and release events.", 8.8)
        self.text(52, 735, "Open the methodology and source links", 8, GREEN, url=self.dashboard+"#methodology")

    def ranking(self, projects, rising=False):
        title = "Rising stars" if rising else "Top 20 repositories"
        subtitle = ("Under 180 days old, fewer than 1,000 stars and at least 10 new stars this week."
                    if rising else "Ranked by new stars over seven days. Select a repository to open its GitHub page.")
        self.page(title, subtitle)
        self.block(40, 153, 515, 27, INK)
        for x, label in [(50, "#"), (76, "REPOSITORY"), (357, "1 DAY"), (416, "7 DAYS"), (481, "30 DAYS"), (544, "TOTAL")]:
            self.text(x, 171, label, 8, "#FFFFFF", True, right=x > 300)
        for i, p in enumerate(projects):
            y = 201 + 28*i
            if i % 2 == 0:
                self.block(40, y-18, 515, 28, LIGHT)
            self.text(50, y, i+1, 9, SOFT)
            self.text(76, y, p["name"], 9, GREEN, True, width=233, url="https://github.com/"+p["name"])
            for x, days in [(357, 1), (416, 7), (481, 30)]:
                self.text(x, y, f"+{gain(p, days):,}", 9, bold=days == 7, right=True)
            self.text(544, y, f'{p["stars"]:,}', 9, right=True)
        if rising and not projects:
            self.text(46, 210, "No projects met the rising criteria this week.")
        if rising and projects:
            self.text(40, 685, "Explore more emerging projects", 13, GREEN, True,
                      url=self.dashboard+"?mode=rising#leaderboard")
            self.text(40, 706, "Filter by field or programming language on the live leaderboard.", 10, SOFT)

    def categories(self, projects):
        self.page("Research fields", "New stars by primary field over the past seven days. Select a field to see its leaderboard.")
        counts = Counter(p["category"] for p in projects)
        stars = Counter()
        for p in projects:
            stars[p["category"]] += gain(p, 7)
        peak = max(1, max(stars.values()))
        for i, (field, value) in enumerate(stars.most_common()):
            y = 170+i*53
            self.text(40, y, field, 11, bold=True, url=self.dashboard+"?"+urlencode({"category":field})+"#leaderboard")
            self.text(231, y, f"{counts[field]} projects", 9, SOFT)
            self.text(555, y, f"+{value:,}", 11, GREEN, True, right=True)
            self.block(40, y+9, 515, 9, LIGHT)
            self.block(40, y+9, 515*value/peak, 9, GREEN)
        self.text(40, 761, "A repository contributes to one field. The selection is refreshed daily from GitHub Search.", 9, SOFT)

    def trends(self, projects):
        self.page("Momentum over 30 days", "Daily star events for the three weekly leaders. Each chart has its own vertical scale.")
        for i, p in enumerate(projects[:3]):
            y = 167 + i*207
            self.text(40, y, p["name"], 12, bold=True, width=378, url="https://github.com/"+p["name"])
            self.text(555, y, f"+{gain(p, 30):,} in 30 days", 9, GREEN, True, right=True)
            self.chart(p["history"], y+23, 117, [GREEN, "#1B65AD", "#8B4BA9"][i])

    def papers(self, papers):
        self.page("Papers with code", "Recent cs.RO abstracts that include a GitHub link. Select a title for arXiv or the project for code.")
        if not papers:
            self.text(40, 172, "No paper links were available for this edition.")
        for i, p in enumerate(papers[:9]):
            y = 167 + i*68
            paper_url = "https://arxiv.org/abs/" + p["id"]
            lines = simpleSplit(p["title"], "Bold", 10, 515)
            for j, line in enumerate(lines[:2]):
                self.text(40, y+j*14, line, 10, bold=True, width=515, url=paper_url)
            self.text(40, y+34, "arXiv "+p["id"], 8.5, SOFT, url=paper_url)
            self.text(159, y+34, p["repo"], 9, GREEN, width=394, url="https://github.com/"+p["repo"])
            self.block(40, y+46, 515, .6, LIGHT)
        self.text(40, 769, "Browse the complete paper index", 9, GREEN, True, url=self.dashboard+"#papers")

    def releases(self, projects):
        self.page("Recent releases", "The most recent public GitHub release per repository in the past 30 days.")
        latest = sorted((p for p in projects if p.get("release")), key=lambda p:p["release"]["day"], reverse=True)
        if not latest:
            self.text(40, 170, "No recent releases were found.")
        for i, p in enumerate(latest[:15]):
            y = 173+i*38
            tag = p["release"]["tag"]
            url = "https://github.com/" + p["name"]
            if i % 2 == 0:
                self.block(40, y-21, 515, 38, LIGHT)
            self.text(49, y, p["release"]["day"], 8.5, SOFT)
            self.text(119, y, p["name"], 9.5, bold=True, width=265, url=url)
            self.text(545, y, tag, 9, GREEN, right=True, width=145, url=url+"/releases/tag/"+quote(tag, safe=""))
        self.text(40, 761, "Browse all releases", 9, GREEN, True, url=self.dashboard+"#releases")
        self.text(555, 761, "Cover artwork credits", 8.5, SOFT, right=True, url=self.dashboard+"assets/credits.txt")

    def build(self, projects, papers):
        rising = [p for p in projects if is_rising(p, self.day)]
        self.cover()
        self.overview(projects, rising)
        self.ranking(projects[:20])
        self.ranking(rising[:15], rising=True)
        self.categories(projects)
        self.trends(projects)
        self.papers(papers)
        self.releases(projects)
        self.canvas.save()
        return self.output.getvalue()


def save_reports(site, day, content):
    reports = site / "reports"
    reports.mkdir(exist_ok=True)
    for name in (f"{day}.pdf", "latest.pdf"):
        target = reports / name
        pending = target.with_suffix(".tmp")
        pending.write_bytes(content)
        pending.replace(target)
    dates = []
    for path in reports.glob("????-??-??.pdf"):
        try:
            edition = date.fromisoformat(path.stem)
        except ValueError:
            continue
        if edition < day - timedelta(days=6):
            path.unlink()
        elif edition <= day:
            dates.append(path.stem)
    return sorted(dates, reverse=True)
