"""Printable weekly briefing and a rolling archive of seven editions."""
import os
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


CJK_FONT = os.environ.get("CJK_FONT", "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc")
FIELDS_ZH = {
    "Robot Learning": "机器人学习", "VLA": "视觉语言动作模型", "Simulation": "仿真",
    "Planning & Control": "规划与控制", "SLAM & Vision": "SLAM 与视觉", "Driving": "自动驾驶",
    "Humanoids": "人形机器人", "Legged": "足式机器人", "Drones": "无人机",
    "Manipulation": "机器人操作", "Robotics": "综合机器人技术",
}


def dashboard_url(base, zh, section="", **params):
    query = urlencode({"lang": "zh" if zh else "en", **params})
    return base + "?" + query + ("#" + section if section else "")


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
    def __init__(self, site, dashboard, day, zh=False):
        self.zh = zh
        if zh and "Chinese" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("Chinese", CJK_FONT))
        for name, file in [("Regular", "DejaVuSans"), ("Bold", "DejaVuSans-Bold")]:
            pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / (file + ".ttf"))))
        self.output = BytesIO()
        self.canvas = Canvas(self.output, pagesize=A4, invariant=True, pageCompression=1)
        self.canvas.setDateFormatter(lambda *_: day.strftime("D:%Y%m%d000000Z"))
        self.canvas.setAuthor("Trending Robotics")
        self.canvas.setSubject("机器人开源项目一周趋势、论文与版本发布" if zh else
                               "Weekly GitHub activity, research papers and releases in open-source robotics")
        self.canvas.setTitle(f"Trending Robotics | {self.t('Weekly report', '机器人开源周报')} | {day}")
        self.base = dashboard
        self.dashboard = dashboard_url(dashboard, zh)
        self.site = site
        self.day = day
        self.start = day - timedelta(days=7)
        self.end = day - timedelta(days=1)
        self.period = self.t(f"{self.start:%d %b %Y} – {self.end:%d %b %Y} UTC",
                             f"{self.start:%Y年%m月%d日} 至 {self.end:%Y年%m月%d日} UTC")

    def t(self, en, zh):
        return zh if self.zh else en

    def text(self, x, y, value, size=10, color=INK, bold=False, right=False, width=None, url=None):
        font = "Bold" if bold else "Regular"
        value = " ".join(str(value).split())
        if self.zh and any("\u3000" <= char <= "\uffef" for char in value):
            font = "Chinese"
        if width and pdfmetrics.stringWidth(value, font, size) > width:
            while value and pdfmetrics.stringWidth(value + "…", font, size) > width:
                value = value[:-1]
            value += "…"
        length = pdfmetrics.stringWidth(value, font, size)
        if right:
            x -= length
        self.canvas.setFillColor(HexColor(color))
        self.canvas.setFont(font, size)
        if font == "Chinese" and bold:
            self.canvas.saveState()
            self.canvas.setStrokeColor(HexColor(color))
            self.canvas.setLineWidth(size * .026)
            self.canvas.drawString(x, HEIGHT - y, value, mode=2)
            self.canvas.restoreState()
        else:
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
        self.text(555, 58, self.t(f"ISSUED   {self.day:%d %b %Y}".upper(), f"发布日期   {self.day:%Y年%m月%d日}"), 9, "#C5CFCD", right=True)
        self.text(36, 133, self.t("Open-source robotics", "机器人开源趋势"), 39, "#FFFFFF", True)
        self.text(36, 189, self.t("Weekly report", "每周报告"), 43, LIME, True)
        self.text(39, 229, self.period, 14, "#CFD9D7")
        self.block(39, 666, 515, 1, "#465250")
        self.text(39, 704, self.t("PROJECTS     /     RESEARCH     /     RELEASES", "开源项目     /     研究论文     /     版本发布"), 10, LIME, True)
        self.text(39, 745, self.t("Explore Trending Robotics ↗", "浏览机器人开源排行榜 ↗"), 15, "#FFFFFF", True, url=self.dashboard)
        self.text(39, 766, self.t("Compare projects and track daily rankings.", "对比项目趋势，追踪每日排名。"), 10, "#B3C0C0")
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
        self.text(40, 805, self.t("Open interactive dashboard ↗", "打开交互式榜单 ↗"), 8, GREEN, url=self.dashboard)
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
            self.text(points[i][0] - 12, y+height+16, self.t(f"{label:%d %b}", f"{label:%m/%d}"), 8, SOFT)

    def overview(self, projects, rising):
        self.page(self.t("Week in review", "一周概览"), self.t("Public GitHub star events across the current sample of robotics repositories.", "统计本期收录的机器人项目在 GitHub 上的公开加星事件。"))
        series = [sum(values) for values in zip(*(p["history"] for p in projects))]
        total = sum(series[-7:])
        previous = sum(series[-14:-7])
        for i, (label, value) in enumerate([(self.t("Repositories", "收录仓库"), len(projects)), (self.t("New stars", "新增星数"), total),
                                               (self.t("Rising projects", "新星项目"), len(rising))]):
            x = 40 + 175*i
            self.block(x, 154, 165, 85, LIGHT)
            self.text(x+13, 180, label, 9, SOFT)
            self.text(x+13, 218, f"{value:,}", 23, GREEN, True)
        self.text(40, 282, self.t("New stars per day", "每日新增星数"), 15, bold=True)
        self.text(555, 282, self.t("30 complete days", "近 30 个完整自然日"), 9, SOFT, right=True)
        self.chart(series, 308, 171)
        self.text(40, 551, self.t("Weekly signals", "本周看点"), 15, bold=True)
        leader = projects[0]
        peak = self.start + timedelta(days=series[-7:].index(max(series[-7:])))
        lines = [
            f'{leader["name"]} led the week with {gain(leader, 7):,} new stars.',
            f'The busiest day was {peak:%d %B}, with {max(series[-7:]):,} star events.',
            f'The previous week had {previous:,} events. The change was {total-previous:+,}.',
        ]
        if self.zh:
            lines = [
                f'{leader["name"]} 本周新增 {gain(leader, 7):,} 颗星，位居榜首。',
                f'{peak:%m月%d日} 新增星数最多，当天共新增 {max(series[-7:]):,} 颗星。',
                f'上周共新增 {previous:,} 颗星，本周较上周变化 {total-previous:+,} 颗。',
            ]
        for i, line in enumerate(lines):
            self.text(40, 579+i*22, line, 10, width=515)
        self.block(40, 659, 515, 86, LIGHT)
        self.text(52, 681, self.t("Reading the data", "数据说明"), 10, bold=True)
        self.text(52, 701, self.t("Periods use complete UTC days. New stars count public events, including any later removed.", "按完整的 UTC 自然日统计。每次公开加星计一次，之后取消也不扣除。"), 8.8)
        self.text(52, 719, self.t("GitHub supplies total stars at collection. ClickHouse supplies star and release events.", "总星数取自采集时的 GitHub 仓库数据。加星和版本发布事件来自 ClickHouse。"), 8.8)
        self.text(52, 735, self.t("Open the methodology and source links", "查看排名方法与数据来源"), 8, GREEN, url=self.dashboard+"#methodology")

    def ranking(self, projects, rising=False):
        title = self.t("Rising stars", "新星项目") if rising else self.t("Top 20 repositories", "本周项目榜前 20 名")
        subtitle = (self.t("Under 180 days old, fewer than 1,000 stars and at least 10 new stars this week.", "创建不足 180 天，总星数少于 1,000，近 7 天新增至少 10 颗星。")
                    if rising else self.t("Ranked by new stars over seven days. Select a repository to open its GitHub page.", "按近 7 天新增星数排名。点击仓库名称可访问 GitHub 项目主页。"))
        self.page(title, subtitle)
        self.block(40, 153, 515, 27, INK)
        for x, label in [(50, "#"), (76, self.t("REPOSITORY", "仓库")), (357, self.t("1 DAY", "1 天")), (416, self.t("7 DAYS", "7 天")), (481, self.t("30 DAYS", "30 天")), (544, self.t("TOTAL", "总星数"))]:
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
            self.text(46, 210, self.t("No projects met the rising criteria this week.", "本周暂无符合条件的新星项目。"))
        if rising and projects:
            self.text(40, 685, self.t("Explore more emerging projects", "浏览更多新星项目"), 13, GREEN, True,
                      url=dashboard_url(self.base, self.zh, "leaderboard", mode="rising"))
            self.text(40, 706, self.t("Filter by field or programming language on the live leaderboard.", "在线榜单支持按研究领域和编程语言筛选。"), 10, SOFT)

    def categories(self, projects):
        self.page(self.t("Research fields", "研究领域"), self.t("New stars by primary field over the past seven days. Select a field to see its leaderboard.", "按主要研究领域统计近 7 天新增星数。点击领域名称可查看对应的排行榜。"))
        counts = Counter(p["category"] for p in projects)
        stars = Counter()
        for p in projects:
            stars[p["category"]] += gain(p, 7)
        peak = max(1, max(stars.values()))
        for i, (field, value) in enumerate(stars.most_common()):
            y = 170+i*53
            self.text(40, y, self.t(field, FIELDS_ZH.get(field, field)), 11, bold=True, url=dashboard_url(self.base, self.zh, "leaderboard", category=field))
            self.text(231, y, self.t(f"{counts[field]} projects", f"{counts[field]} 个项目"), 9, SOFT)
            self.text(555, y, f"+{value:,}", 11, GREEN, True, right=True)
            self.block(40, y+9, 515, 9, LIGHT)
            self.block(40, y+9, 515*value/peak, 9, GREEN)
        self.text(40, 761, self.t("A repository contributes to one field. The selection is refreshed daily from GitHub Search.", "每个仓库只归入一个领域。每日通过 GitHub 搜索更新项目列表。"), 9, SOFT)

    def trends(self, projects):
        self.page(self.t("Momentum over 30 days", "近 30 天增长趋势"), self.t("Daily star events for the three weekly leaders. Each chart has its own vertical scale.", "本周排名前三的项目每日新增星数。各图纵轴刻度独立。"))
        for i, p in enumerate(projects[:3]):
            y = 167 + i*207
            self.text(40, y, p["name"], 12, bold=True, width=378, url="https://github.com/"+p["name"])
            self.text(555, y, self.t(f"+{gain(p, 30):,} in 30 days", f"30 天新增 {gain(p, 30):,} 颗星"), 9, GREEN, True, right=True)
            self.chart(p["history"], y+23, 117, [GREEN, "#1B65AD", "#8B4BA9"][i])

    def papers(self, papers):
        self.page(self.t("Papers with code", "论文与代码"), self.t("Recent cs.RO abstracts that include a GitHub link. Select a title for arXiv or the project for code.", "近期在摘要中提供 GitHub 链接的 cs.RO 论文。点击标题查看原文，点击仓库名称获取代码。"))
        if not papers:
            self.text(40, 172, self.t("No paper links were available for this edition.", "本期暂无论文链接。"))
        for i, p in enumerate(papers[:9]):
            y = 167 + i*68
            paper_url = "https://arxiv.org/abs/" + p["id"]
            lines = simpleSplit(p["title"], "Bold", 10, 515)
            for j, line in enumerate(lines[:2]):
                self.text(40, y+j*14, line, 10, bold=True, width=515, url=paper_url)
            self.text(40, y+34, "arXiv "+p["id"], 8.5, SOFT, url=paper_url)
            self.text(159, y+34, p["repo"], 9, GREEN, width=394, url="https://github.com/"+p["repo"])
            self.block(40, y+46, 515, .6, LIGHT)
        self.text(40, 769, self.t("Browse the complete paper index", "浏览全部论文与代码"), 9, GREEN, True, url=self.dashboard+"#papers")

    def releases(self, projects):
        self.page(self.t("Recent releases", "最新版本发布"), self.t("The most recent public GitHub release per repository in the past 30 days.", "每个仓库近 30 天内在 GitHub 上公开发布的最新版本。"))
        latest = sorted((p for p in projects if p.get("release")), key=lambda p:p["release"]["day"], reverse=True)
        if not latest:
            self.text(40, 170, self.t("No recent releases were found.", "近期暂无版本发布。"))
        for i, p in enumerate(latest[:15]):
            y = 173+i*38
            tag = p["release"]["tag"]
            url = "https://github.com/" + p["name"]
            if i % 2 == 0:
                self.block(40, y-21, 515, 38, LIGHT)
            self.text(49, y, p["release"]["day"], 8.5, SOFT)
            self.text(119, y, p["name"], 9.5, bold=True, width=265, url=url)
            self.text(545, y, tag, 9, GREEN, right=True, width=145, url=url+"/releases/tag/"+quote(tag, safe=""))
        self.text(40, 761, self.t("Browse all releases", "浏览全部版本发布"), 9, GREEN, True, url=self.dashboard+"#releases")
        self.text(555, 761, self.t("Cover artwork credits", "封面素材来源"), 8.5, SOFT, right=True, url=self.base+"assets/credits.txt")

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


def save_reports(site, day, english, chinese):
    """Rotate by issue date, keeping both languages together."""
    root = site / "reports"
    folders = (root, root / "zh")
    for folder, content in zip(folders, (english, chinese)):
        folder.mkdir(parents=True, exist_ok=True)
        for name in (f"{day}.pdf", "latest.pdf"):
            target = folder / name
            pending = target.with_suffix(".tmp")
            pending.write_bytes(content)
            pending.replace(target)

    names = {path.stem for folder in folders for path in folder.glob("????-??-??.pdf")}
    dates = []
    for name in sorted(names, reverse=True):
        try:
            edition = date.fromisoformat(name)
        except ValueError:
            continue
        paths = [folder / f"{name}.pdf" for folder in folders]
        if edition <= day and len(dates) < 7 and all(path.is_file() for path in paths):
            dates.append(name)
        else:
            for path in paths:
                path.unlink(missing_ok=True)
    return dates
