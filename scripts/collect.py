"""Build a robotics index from GitHub Search and public GitHub events."""
import hashlib
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageFont
from reportlab.graphics.barcode.qr import QrCodeWidget
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

if __package__:
    from .report import Briefing, CJK_FONT, FIELDS_ZH, dashboard_url, gain, is_rising, save_reports
else:
    from report import Briefing, CJK_FONT, FIELDS_ZH, dashboard_url, gain, is_rising, save_reports

ROOT = Path(__file__).resolve().parents[1]
TODAY = datetime.now(timezone.utc).date()
SEARCHES = {
    "robotics": "topic:robotics stars:>100",
    "learning": 'robot-learning OR robot-manipulation OR vision-language-action OR embodied-ai in:topics stars:>30',
    "simulation": 'robot-simulation OR isaaclab OR mujoco OR robot-arm in:topics stars:>30',
    "navigation": 'slam OR autonomous-driving OR motion-planning OR ros2 in:topics stars:>100',
    "humanoids": 'humanoid OR humanoid-robot OR legged-robots OR quadruped in:topics stars:>30',
    "labs": 'user:Physical-Intelligence user:huggingface user:openvla user:unitreerobotics user:LeCAR-Lab user:NVlabs user:google-deepmind user:rail-berkeley user:robot-learning-freiburg user:openai robot stars:>50',
    "models": 'VLA OR "robot learning" OR "robot manipulation" OR "humanoid robot" in:description stars:>100',
    "maintainers": "user:Physical-Intelligence user:openvla user:OpenDriveLab user:genesis-embodied-ai user:haosulab user:leggedrobotics user:ARISE-Initiative user:tonyzhaozh user:octo-models user:frankaemika user:StanfordVL stars:>500",
    "new": 'robotics OR robot-learning OR humanoid OR vision-language-action OR embodied-ai in:topics created:>=' + str(TODAY - timedelta(days=60)) + " stars:>=5",
}
SESSION = requests.Session()
SESSION.headers["User-Agent"] = "Trending-Robotics/1.0"
SESSION.mount("https://", HTTPAdapter(max_retries=Retry(
    total=3, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504)
)))


def fetch(url, **params):
    headers = {}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    response = SESSION.get(url, params=params, headers=headers, timeout=(10, 55))
    response.raise_for_status()
    return response


def search():
    projects = {}
    for i, (topic, terms) in enumerate(SEARCHES.items()):
        if i:
            time.sleep(7)
        data = fetch("https://api.github.com/search/repositories",
                     q=terms + " archived:false fork:false", sort="stars", per_page=100).json()
        print(topic, len(data["items"]), flush=True)
        if data["incomplete_results"] or (topic != "new" and not data["items"]):
            raise RuntimeError(f"Incomplete search for {topic}")
        for item in data["items"]:
            projects[item["full_name"].lower()] = {
                "name": item["full_name"], "stars": item["stargazers_count"],
                "about": " ".join((item["description"] or "").split())[:280],
                "created": item["created_at"][:10], "language": item["language"],
                "topics": item["topics"], "owner": item["owner"]["id"],
                "homepage": item.get("homepage") or "",
            }
    return projects


CATEGORIES = {
    "Driving": r"autonomous[- ]driving|openpilot|autoware|driving system|self[- ]driving|bevformer|openpcdet|highwayenv|waymo|apolloauto|carla-simulator",
    "VLA": r"vision.language.action|\bvla\b|openpi\b|vla[-_]|vla\b|pi.zero|octo-models",
    "Humanoids": r"humanoid|biped|whole.body|unitree[-_ ]g1|robotic soccer",
    "Legged": r"legged|quadruped|robot dog|spot.mini|locomotion|unitree[-_ ]go2",
    "Manipulation": r"grasp|gripper|manipulat|robot(ic)? arm|dexter|aloha|teleop|tonyzhaozh|pick.and.place",
    "SLAM & Vision": r"slam\b|odometry|point.cloud|lidar|visual.inertial|localization|sensor.fusion|apriltag|loam\b|open.vins|cartographer|pose estimation|3d mapping",
    "Drones": r"drone|aerial vehicles?|quadcopter|ardupilot|px4.autopilot|\buav\b",
    "Simulation": r"simulat|mujoco|isaac.?lab|gazebo|physics engine|physics simulation|genesis.world|habitat-lab|bullet3|newton-physics",
    "Planning & Control": r"planning|trajectory|navigation|optimal control|robot control|robotics.toolbox|pinocchio|kinematics|pythonrobotics|robotlocomotion|nav2|robot dynamics",
    "Robot Learning": r"robot.learn|polic(y|ies)|embodied|robotic.learning|lerobot|imitation.learning|reinforcement.learning|robot foundation|robotic intelligence|maniskill|robomimic",
    "Robotics": r"\brobots?\b|robotics|ros2\b|ros-2\b|unitree|ros.org|roboticist",
}
EXCLUDE = re.compile(
    r"awesome|paper[-_ ]list|coregold|usdt|crack(ed)?\b|rob-papen|whatsapp|"
    r"crypto|interview|cs-video-courses|cs249r|ai-deadlines|autogpt|crawler|"
    r"easyspider|huggingface/datasets|nvidia/skills|questdb|nicegui|text-to-cad|"
    r"ml[-_ ]course|job-notes|handbook|resource list|curated list|blender add-on|"
    r"chatbot|learning-tutorials|/ai_worker|/opencog|/paddleseg|/py-xiaozhi|"
    r"openlambda\b|rl-baselines3-zoo|unity.*animation pack|/every-embodied|"
    r"/dive-into-embodied-ai|/gamecue-ai|/opengenie|adobe|/opendm|/mvision|"
    r"/ai-path\b|/robodaily\b|/sana\b|/embodied-ai-guide\b|/embodied-ai(?:-daily)?\s|"
    r"/rocketbox-threejs\b|/matlab-simulink-challenge-project-hub\b"
)
NAME = re.compile(r"[a-zA-Z0-9-]+/[\w.-]+", re.ASCII)
OVERRIDES = {
    "atsushisakai/pythonrobotics": "Planning & Control",
    "google-deepmind/mujoco": "Simulation",
    "huggingface/lerobot": "Robot Learning",
    "isaac-sim/isaaclab": "Simulation",
    "physical-intelligence/openpi": "VLA",
    "robotlocomotion/drake": "Planning & Control",
    "cartographer-project/cartographer": "SLAM & Vision",
    "borglab/gtsam": "SLAM & Vision",
    "facebookresearch/map-anything": "SLAM & Vision",
    "jhu-lcsr/handeye_calib_camodocal": "SLAM & Vision",
    "kornia/kornia": "SLAM & Vision",
    "robocasa/robocasa": "Simulation",
    "arise-initiative/robosuite": "Simulation",
    "enactic/openarm": "Manipulation",
    "csu-jpg/labatlas": "Robot Learning",
    "ayproject/xiao-robot-lab": "Robotics",
    "hybridgroup/gobot": "Robotics",
    "hybridgroup/cylon": "Robotics",
    "dora-rs/dora": "Robotics",
}


def classify(item):
    name = item["name"].lower()
    about = item["about"].lower()
    if not NAME.fullmatch(name) or EXCLUDE.search(name + " " + about):
        return None
    if name in OVERRIDES:
        return OVERRIDES[name]
    text = name.split("/")[1] + " " + about + " " + " ".join(item["topics"])
    for category, pattern in CATEGORIES.items():
        if re.search(pattern, text):
            return category
    return None


def select(items):
    projects = []
    for item in items.values():
        category = classify(item)
        if not category:
            continue
        row = {k: item[k] for k in ("name", "stars", "about", "created", "language", "owner")}
        row["category"] = category
        paper = re.search(r"arxiv.org/(?:abs|pdf)/(\d{4}\.\d{4,5})", item["homepage"] + " " + item["about"])
        if paper:
            row["arxiv"] = paper.group(1)
        projects.append(row)
    return sorted(projects, key=lambda p: p["name"].lower())


def events(projects, day):
    """Aggregate public star events in complete UTC days, newest releases included."""
    start = day - timedelta(days=30)
    until = day - timedelta(days=1)
    cutoff = f"{until} 23:00:00"
    coverage_query = f"""SELECT count() FROM github_events
        WHERE event_type = 'WatchEvent' AND created_at >= toDateTime('{cutoff}', 'UTC')
        AND created_at < toDateTime('{day}', 'UTC')"""
    coverage = fetch("https://play.clickhouse.com/", user="play", query=" ".join(coverage_query.split()))
    if int(coverage.text) == 0:
        raise RuntimeError(f"Public events through {until} UTC have not arrived")
    series = {p["name"]: [0] * 30 for p in projects}
    releases = {}
    for offset in range(0, len(projects), 100):
        batch = projects[offset:offset + 100]
        names = ",".join("'" + p["name"] + "'" for p in batch)
        query = f"""
        SELECT repo_name, toDate(created_at, 'UTC') AS day,
               countIf(event_type = 'WatchEvent') AS stars,
               argMaxIf(release_tag_name, created_at, event_type = 'ReleaseEvent') AS tag
        FROM github_events
        WHERE event_type IN ('WatchEvent', 'ReleaseEvent') AND repo_name IN ({names})
          AND created_at >= toDateTime('{start}', 'UTC')
          AND created_at < toDateTime('{day}', 'UTC')
        GROUP BY repo_name, day FORMAT JSONEachRow
        """
        response = fetch("https://play.clickhouse.com/", user="play", query=" ".join(query.split()))
        if not response.text.strip():
            raise RuntimeError("Empty event batch")
        for line in response.text.splitlines():
            event = json.loads(line)
            name = event["repo_name"]
            index = (datetime.fromisoformat(event["day"]).date() - start).days
            series[name][index] = int(event["stars"])
            if event["tag"] and event["day"] > releases.get(name, {}).get("day", ""):
                releases[name] = {"day": event["day"], "tag": event["tag"]}
    if not all(sum(values[i] for values in series.values()) for i in range(30)):
        raise RuntimeError(f"Missing public event history through {until}")
    for item in projects:
        item["history"] = series[item["name"]]
        if item["name"] in releases:
            item["release"] = releases[item["name"]]


def extract_papers(digest):
    links = []
    for paper in digest["papers"]:
        if "cs.RO" not in paper["categories"]:
            continue
        if not re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", paper["arxiv_id"]):
            continue
        for repo in re.findall(r"https?://github\.com/([a-zA-Z0-9-]+/[\w.-]+)", paper["abstract"], re.ASCII):
            repo = re.sub(r"\.git$", "", repo.rstrip("."), flags=re.I)
            if NAME.fullmatch(repo) and repo.split("/")[1] not in ("..", "."):
                links.append({"id": paper["arxiv_id"], "title": paper["title"],
                              "repo": repo, "date": digest["date"]})
    return links


SITE = ROOT / "docs"
ARXIV_DIGEST = "https://raw.githubusercontent.com/Liding-Zhang/robotics-arxiv-digest/main/reports/latest.json"
DEFAULT_REPOSITORY = "Liding-Zhang/trending-robotics"


def repository_url(repository):
    return "https://github.com/" + repository


def paper_index(previous, digest, day):
    cutoff = str(day - timedelta(days=29))
    rows = (previous + extract_papers(digest)) if digest else previous
    by_link = {}
    for paper in sorted(rows, key=lambda row: row["date"], reverse=True):
        if cutoff <= paper["date"] <= str(day):
            by_link.setdefault((paper["id"], paper["repo"].lower()), paper)
    return list(by_link.values())


def recent_papers(previous, day):
    """Recover missed editions from the digest's ten-day archive."""
    papers = paper_index(previous, None, day)
    try:
        latest = fetch(ARXIV_DIGEST).json()
        papers = paper_index(papers, latest, day)
        last_date = datetime.fromisoformat(latest["date"]).date()
        known = {p["date"] for p in previous}
        for offset in range(1, 10):
            date = str(last_date - timedelta(days=offset))
            if date in known:
                continue
            try:
                edition = fetch(ARXIV_DIGEST.replace("latest.json", date + ".json")).json()
            except requests.HTTPError as error:
                if error.response.status_code == 404:
                    continue
                raise
            papers = paper_index(papers, edition, day)
    except (requests.RequestException, ValueError, KeyError) as error:
        print(f"Could not load a digest edition, keeping recent paper links: {error}")
    return papers


def weekly_table(ranking, zh):
    rows = ["| 排名 | 仓库 | 研究领域 | 近 7 天新增星数 | 总星数 |" if zh else
            "| Rank | Repository | Category | New stars in 7 days | Total stars |",
            "| ---: | --- | --- | ---: | ---: |"]
    for rank, project in enumerate(ranking, 1):
        name = project["name"]
        field = project["category"]
        label = FIELDS_ZH.get(field, field) if zh else field
        rows.append(f'| {rank} | [{name}]({repository_url(name)}) | {label} '
                    f'| +{gain(project, 7):,} | {project["stars"]:,} |')
    return "\n".join(rows)


def markdown_text(text):
    return re.sub(r"([\\\[\]*_<>|])", r"\\\1", " ".join(text.split()))


def highlights(ranking, papers, day, base, zh):
    dashboard = dashboard_url(base, zh)
    leaders = {}
    rising = []
    for project in ranking:
        leaders.setdefault(project["category"], project)
        if is_rising(project, day):
            rising.append(project)
    sections = []
    if rising:
        title = "新星项目" if zh else "Rising stars"
        description = ("创建不足 180 天，总星数少于 1,000，近 7 天新增至少 10 颗星。" if zh else
                       "Projects under 180 days old with fewer than 1,000 stars and at least 10 new stars this week.")
        more = "查看更多新星项目" if zh else "Explore rising projects"
        sections.extend([f"## 🚀 {title}", description, weekly_table(rising[:5], zh),
                         f"[{more}]({dashboard}&mode=rising#leaderboard)"])
    rows = ["| 领域 | 项目数 | 本周榜首 | 榜首新增星数 |" if zh else
            "| Field | Projects | Weekly leader | New stars |", "| --- | ---: | --- | ---: |"]
    for field, project in sorted(leaders.items()):
        url = dashboard_url(base, zh, "leaderboard", category=field)
        label = FIELDS_ZH.get(field, field) if zh else field
        count = sum(p["category"] == field for p in ranking)
        repo = project["name"]
        rows.append(f"| [{label}]({url}) | {count} | [{repo}]({repository_url(repo)}) | +{gain(project, 7):,} |")
    sections.extend(["## 🧭 按研究领域浏览" if zh else "## 🧭 Explore by field", "\n".join(rows)])
    if papers:
        rows = [f'- [{markdown_text(p["title"])}](https://arxiv.org/abs/{p["id"]}) · '
                f'[{p["repo"]}]({repository_url(p["repo"])})' for p in papers[:5]]
        sections.extend(["## 📚 最新论文与代码" if zh else "## 📚 Latest papers with code", "\n".join(rows), f"[{'浏览全部论文' if zh else 'Browse all paper links'}]({dashboard}#papers)"])
    releases = sorted((p for p in ranking if p.get("release")), key=lambda p: p["release"]["day"], reverse=True)
    if releases:
        rows = []
        for project in releases[:5]:
            name = project["name"]
            tag = project["release"]["tag"]
            url = repository_url(name) + "/releases/tag/" + quote(tag, safe="")
            rows.append(f'- {project["release"]["day"]} · [{name} · {markdown_text(tag)}]({url})')
        sections.extend(["## 📦 最新版本发布" if zh else "## 📦 Latest releases", "\n".join(rows), f"[{'按日期查看版本发布' if zh else 'See releases by date'}]({dashboard}#releases)"])
    return "\n\n".join(sections)


def weekly_card(ranking, start, through, dashboard, zh):
    image = Image.new("RGB", (1920, 1080), "#090e10")
    draw = ImageDraw.Draw(image)
    bold = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    heading = ImageFont.truetype(CJK_FONT if zh else bold, 69)
    caption = ImageFont.truetype(CJK_FONT if zh else bold, 27)
    label = ImageFont.truetype(bold, 27)
    name_font = ImageFont.truetype(bold, 38)
    accent, ink, muted = "#b5fa45", "#f0f4f5", "#a1afba"
    with Image.open(SITE / "assets/favicon.png") as mark:
        logo = mark.resize((64, 64), Image.Resampling.LANCZOS)
        image.paste(logo, (85, 68), logo)
    draw.text((172, 100), "TRENDING ROBOTICS", font=label, fill=accent, anchor="lm")
    draw.text((85, 171), "机器人开源趋势周榜" if zh else "This week in open-source robotics", font=heading, fill=ink, stroke_width=2 if zh else 0)
    draw.text((85, 283), f"{start}  –  {through} UTC" if zh else f"{start:%d %b %Y}  –  {through:%d %b %Y} UTC", font=label, fill=muted)
    draw.text((1410, 303), "30 天趋势" if zh else "30-DAY TREND", font=caption, fill=muted, anchor="mm")
    draw.text((1798, 303), "7 天新增" if zh else "7D STARS", font=caption, fill=muted, anchor="rm")
    for index, project in enumerate(ranking[:5], 1):
        y = 361 + 113 * (index - 1)
        draw.rounded_rectangle((85, y, 1835, y + 97), radius=12, fill="#161f20")
        draw.text((121, y + 49), str(index).zfill(2), font=label, fill=muted, anchor="lm")
        name = project["name"]
        while draw.textlength(name, font=name_font) > 975:
            name = name[:-2].rstrip("…") + "…"
        draw.text((211, y + 49), name, font=name_font, fill=ink, anchor="lm")
        peak = max(1, max(project["history"]))
        points = [(1265 + i*10, y + 76 - 53*value/peak) for i, value in enumerate(project["history"])]
        draw.line(points, fill=accent, width=4, joint="curve")
        draw.text((1798, y + 49), f"+{gain(project, 7):,}", font=name_font, fill=accent, anchor="rm")
    draw.text((85, 977), dashboard, font=label, fill=muted)
    qr = QrCodeWidget(dashboard)
    qr.qr.make()
    modules = qr.qr.modules
    pixels = Image.new("1", (len(modules) + 8, len(modules) + 8), 1)
    for y, row in enumerate(modules):
        for x, filled in enumerate(row):
            if filled:
                pixels.putpixel((x + 4, y + 4), 0)
    side = pixels.width * 5
    image.paste(pixels.resize((side, side), Image.Resampling.NEAREST), (1835-side, 53))
    image.save(SITE / "assets" / ("weekly-zh.png" if zh else "weekly.png"), optimize=True)



def publish(projects, papers, day, repository):
    start = day - timedelta(days=7)
    through = day - timedelta(days=1)
    owner, name = repository.split("/")
    dashboard = f"https://{owner.lower()}.github.io/{name}/"
    ranking = sorted(projects, key=lambda p: (-gain(p, 7), -p["stars"], p["name"].lower()))
    english = Briefing(SITE, dashboard, day).build(ranking, papers)
    chinese = Briefing(SITE, dashboard, day, zh=True).build(ranking, papers)
    editions = save_reports(SITE, day, english, chinese)
    # A corrected PDF can replace the same day's edition under the same filename.
    report_version = hashlib.sha256(english + chinese).hexdigest()[:12]
    site_data = {
        "date": str(day), "through": str(through), "repository": repository,
        "projects": projects, "papers": papers, "reports": editions,
        "reportVersion": report_version, "fieldsZh": FIELDS_ZH,
    }
    (SITE / "data.json").write_text(json.dumps(site_data, ensure_ascii=False, separators=(",", ":")) + "\n",
                                   encoding="utf-8")
    for zh in (False, True):
        weekly_card(ranking, start, through, dashboard_url(dashboard, zh), zh)
        write_readme(ranking, papers, day, repository, dashboard, report_version, zh)


def write_readme(projects, papers, day, repository, base, version, zh):
    start, through = day - timedelta(days=7), day - timedelta(days=1)
    dashboard = dashboard_url(base, zh)
    report_url = f"{base}reports/{'zh/' if zh else ''}latest.pdf?v={version}"
    table = weekly_table(projects[:10], zh)
    extra = highlights(projects, papers, day, base, zh)
    source = repository_url(repository)
    stars = sum(gain(p, 7) for p in projects)
    fields = len({p["category"] for p in projects})
    languages = "[English](README.md) · **简体中文**" if zh else "**English** · [简体中文](README.zh-CN.md)"
    summary = (f"**{len(projects):,} 个仓库** · **{fields} 个领域** · **本周新增 {stars:,} 颗星**" if zh else
               f"**{len(projects):,} repositories** · **{fields} fields** · **{stars:,} new stars this week**")
    links = [
        ("今日榜单" if zh else "Daily movers", "&days=1#leaderboard"),
        ("新星项目" if zh else "Rising stars", "&mode=rising#leaderboard"),
        ("项目对比" if zh else "Compare projects", "#insights"),
        ("论文" if zh else "Papers", "#papers"),
        ("版本发布" if zh else "Releases", "#releases"),
    ]
    navigation = " &nbsp; · &nbsp; ".join(f"[{text}]({dashboard}{path})" for text, path in links)
    dashboard_badge = quote("在线榜单" if zh else "Live_dashboard")
    pdf_badge = quote("查看中文周报_PDF" if zh else "View_weekly_PDF")
    suggest_badge = quote("推荐项目" if zh else "Suggest_a_project")
    readme = f"""<div align="center">

{languages}

<a href="{dashboard}"><img src="docs/assets/banner.jpg" alt="Trending Robotics — GitHub trends, papers and releases for open-source robotics" width="100%"></a>

[![Dashboard](https://img.shields.io/badge/{dashboard_badge}-101512?style=for-the-badge&logo=githubpages&logoColor=B5FA45)]({dashboard})
<a href="{report_url}" target="_blank" rel="noopener"><img alt="{'查看中文周报 PDF' if zh else 'View weekly PDF'}" src="https://img.shields.io/badge/{pdf_badge}-B5FA45?style=for-the-badge&amp;logo=readthedocs&amp;logoColor=101512"></a>
[![Suggest a project](https://img.shields.io/badge/{suggest_badge}-101512?style=for-the-badge&logo=github&logoColor=white)]({source}/issues/new?template=project.yml)

[![Daily update]({source}/actions/workflows/publish.yml/badge.svg)]({source}/actions/workflows/publish.yml)
[![Stars](https://img.shields.io/github/stars/{repository}?style=flat&color=8acc38)]({source}/stargazers)
[![Forks](https://img.shields.io/github/forks/{repository}?style=flat)]({source}/forks)
[![License](https://img.shields.io/badge/license-MIT-57616b)](LICENSE)

{summary}

{navigation}

</div>
"""
    if zh:
        readme += f"""
## 机器人开源趋势周榜

**{start:%Y年%m月%d日} 至 {through:%Y年%m月%d日} UTC** · 按 GitHub 公开新增星数排名。

{table}

<a href="{report_url}" target="_blank" rel="noopener"><strong>查看八页中文周报 PDF ↗</strong></a> · [往期报告]({dashboard}#reports) · [分享周榜海报](docs/assets/weekly-zh.png) · [下载数据](docs/data.json)

[![本周排行榜和近 30 天趋势](docs/assets/weekly-zh.png)]({dashboard}#insights)

{extra}

## 排名方法与收录范围

我们根据机器人相关主题、研究团队和项目简介搜索 GitHub，再按分类与排除规则筛选仓库。星数变化来自 [GH Archive](https://www.gharchive.org/) 收录的公开事件，通过 [ClickHouse 公共数据集](https://clickhouse.com/docs/getting-started/example-datasets/github) 统计。每个统计周期只包含完整的 UTC 自然日。每次加星计一次，之后取消也不扣除。总星数取自采集时的 GitHub 仓库数据。

新星项目须创建不足 180 天，总星数少于 1,000，近 7 天新增至少 10 颗星。论文索引提取自[机器人 arXiv 日报](https://github.com/Liding-Zhang/robotics-arxiv-digest)收录的 cs.RO 论文摘要中的 GitHub 链接。版本发布列表只展示每个仓库近 30 天内公开发布的最新版本。

每天生成中英文两份 PDF，统计此前 7 个完整的 UTC 自然日。归档按发布日期保留最近 7 期，遇到断更也保留 7 期。同一天的修订会替换原报告。

## 本地运行

```sh
python -m http.server 8000 --directory docs
```

打开[中文榜单](http://localhost:8000/?lang=zh)。如需刷新数据并生成报告，请在 Linux 上安装字体和依赖后运行采集脚本。

```sh
sudo apt-get install fonts-dejavu-core fonts-wqy-microhei
python -m pip install -r requirements.txt
python scripts/collect.py
```

GitHub Actions 每天更新数据，首次未成功发布时会再次尝试。榜单、双语 README 和海报提交到 `main`，PDF 仅保存在 `gh-pages` 的网站快照中。

---

由 [Liding Zhang](https://liding-zhang.github.io/) 创建 · [推荐项目]({source}/issues/new?template=project.yml) · [素材来源](docs/assets/credits.txt) · [MIT 许可证](LICENSE)
"""
    else:
        readme += f"""
## This week in robotics

**{start:%d %b %Y} – {through:%d %b %Y} UTC** · Ranked by public GitHub star events.

{table}

<a href="{report_url}" target="_blank" rel="noopener"><strong>View the eight-page PDF ↗</strong></a> · [Report archive]({dashboard}#reports) · [Share the weekly poster](docs/assets/weekly.png) · [Download JSON](docs/data.json)

[![Weekly leaderboard and 30-day trend chart](docs/assets/weekly.png)]({dashboard}#insights)

{extra}

## Methodology and coverage

The collector selects candidates from GitHub Search using robotics topics, research groups, and repository descriptions, then applies category and exclusion rules. The dashboard measures public GitHub star events from [GH Archive](https://www.gharchive.org/) through [ClickHouse's public dataset](https://clickhouse.com/docs/getting-started/example-datasets/github). Windows cover complete UTC days. The increase counts new star events and includes no adjustment for unstars. Total stars come from the GitHub repository metadata at collection time.

Rising projects are less than 180 days old as of the snapshot, have fewer than 1,000 total stars, and gained at least 10 stars in the latest seven days. The paper index uses GitHub URLs from cs.RO abstracts in the [Robotics arXiv Digest](https://github.com/Liding-Zhang/robotics-arxiv-digest). Each project shows its latest public GitHub release within the past 30 days.

Each daily PDF is available in English and Simplified Chinese and covers the previous seven complete UTC days. The archive keeps the seven most recent editions, even if a day is skipped. A correction replaces the edition for that date.

## Run locally

```sh
python -m http.server 8000 --directory docs
```

Open [localhost:8000](http://localhost:8000). To refresh the bundled dataset, install the dependencies and run the collector on Linux with DejaVu Sans and WenQuanYi Micro Hei installed.

```sh
sudo apt-get install fonts-dejavu-core fonts-wqy-microhei
python -m pip install -r requirements.txt
python scripts/collect.py
```

GitHub Actions refreshes the data daily, with a second attempt if the first snapshot is missing. The workflow commits rankings and dashboard assets to `main`. It restores published reports from `gh-pages` and replaces that branch with a single site snapshot. PDFs stay out of new commits on `main`.

---

Created by [Liding Zhang](https://liding-zhang.github.io/) · [Suggest a project]({source}/issues/new?template=project.yml) · [Artwork credits](docs/assets/credits.txt) · [MIT License](LICENSE)
"""
    (ROOT / ("README.zh-CN.md" if zh else "README.md")).write_text(readme, encoding="utf-8")


def main():
    projects = select(search())
    events(projects, TODAY)
    data_path = SITE / "data.json"
    previous = json.loads(data_path.read_text(encoding="utf-8"))["papers"] if data_path.exists() else []
    publish(projects, recent_papers(previous, TODAY), TODAY,
            os.environ.get("GITHUB_REPOSITORY", DEFAULT_REPOSITORY))
    print(f"Published {len(projects)} repositories through {TODAY - timedelta(days=1)} UTC")


if __name__ == "__main__":
    main()
