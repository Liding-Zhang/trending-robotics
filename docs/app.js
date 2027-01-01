"use strict";

const get = (id) => document.getElementById(id);
const format = new Intl.NumberFormat("en-US");
let dateFormat;
let chinese = false;
let snapshot;
const t = (en, zh) => chinese ? zh : en;
const categoryName = name => t(name, snapshot?.fieldsZh?.[name] || name);
const starsLabel = days => t(days + "D stars", days + " 天新增");

function preferredLanguage() {
  const lang = new URLSearchParams(location.search).get("lang");
  if (lang === "zh" || lang === "en") return lang;
  try { return localStorage.getItem("trending-language") || "en"; }
  catch { return "en"; }
}

function setLanguage(lang) {
  chinese = lang === "zh";
  document.documentElement.lang = t("en", "zh-Hans");
  document.title = t("Trending Robotics · Open-source robotics leaderboard", "机器人开源趋势 · Trending Robotics");
  dateFormat = new Intl.DateTimeFormat(document.documentElement.lang,
    { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
  const toggle = get("locale");
  toggle.hidden = false;
  toggle.title = t("切换到中文", "Switch to English");
  toggle.setAttribute("aria-label", toggle.title);
  document.querySelectorAll("[data-zh]").forEach(node => {
    node.dataset.en ??= node.textContent;
    node.textContent = t(node.dataset.en, node.dataset.zh);
  });
  document.querySelectorAll("[data-zh-label]").forEach(node => {
    node.dataset.enLabel ??= node.getAttribute("aria-label");
    node.setAttribute("aria-label", t(node.dataset.enLabel, node.dataset.zhLabel));
  });
  document.querySelectorAll("#methodology [lang]").forEach(node => {
    node.hidden = node.lang !== document.documentElement.lang;
  });
  updateNavigation();
  document.querySelectorAll(".brand").forEach(anchor => { anchor.href = "?lang=" + lang; });
  document.querySelector("a.report").href = reportUrl("latest", snapshot?.reportVersion);
  get("poster").href = t("assets/weekly.png", "assets/weekly-zh.png");
  get("search").placeholder = t("Search repositories", "搜索仓库");
  if (!snapshot) return;
  get("updated").textContent = dateFormat.format(new Date(snapshot.through)) + " UTC";
  for (const option of get("categories").options) {
    if (option.value) option.text = categoryName(option.value);
  }
  [...get("compare-picks").children].forEach((select, index) => {
    select.setAttribute("aria-label", t("Compare repository ", "对比仓库 ") + (index + 1));
    if (index) select.options[0].text = t("None", "不选择");
  });
  fieldMap(snapshot.projects);
  render(snapshot);
  get("compare-picks").dispatchEvent(new Event("change"));
}
const state = { days: 7, mode: "all", limit: 15 };
const views = {
  leaderboard: ["Leaderboard", "Ranked by new GitHub stars in complete UTC days."],
  insights: ["Insights", "Compare project activity and explore the fields gaining attention."],
  reports: ["PDF reports", "Browse the seven most recent editions. Each covers seven complete UTC days."],
  papers: ["Papers with code", "GitHub links from the past 30 days of cs.RO abstracts in the Robotics arXiv Digest."],
  releases: ["Recent releases", "The latest release per project in the past 30 days, sorted by date."],
};
const viewsZh = {
  leaderboard: ["排行榜", "按完整 UTC 自然日内新增的 GitHub 星数排名。"],
  insights: ["趋势分析", "对比项目热度，了解哪些研究领域正受到关注。"],
  reports: ["PDF 报告", "保留最近 7 期，每期涵盖此前 7 个完整的 UTC 自然日。"],
  papers: ["论文与代码", "收录机器人 arXiv 日报近 30 天 cs.RO 论文摘要中的 GitHub 链接。"],
  releases: ["版本发布", "按日期排列，展示每个项目近 30 天内发布的最新版本。"],
};
const gain = (project, days) => project.history.slice(-days).reduce((sum, count) => sum + count, 0);

function element(tag, content = "", className = "") {
  const node = document.createElement(tag);
  node.textContent = content;
  if (className) node.className = className;
  return node;
}

function link(text, href) {
  const anchor = element("a", text);
  anchor.href = href;
  return anchor;
}

function repoUrl(name) {
  return "https://github.com/" + name.split("/").map(encodeURIComponent).join("/");
}

function sparkline(history, through) {
  const graph = element("canvas");
  graph.width = 176;
  graph.height = 54;
  graph.setAttribute("role", "img");
  graph.setAttribute("aria-label", t("New stars on each of the last 30 days, oldest first: ", "近 30 天每日新增星数（从早到晚）") + history.join(", "));
  const ctx = graph.getContext("2d");
  const max = Math.max(1, ...history);
  ctx.strokeStyle = "#a6d95f";
  ctx.lineWidth = 2.4;
  ctx.lineJoin = "round";
  ctx.beginPath();
  history.forEach((count, index) => {
    const x = 2 + 172 * index / (history.length - 1);
    const y = 50 - 45 * count / max;
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
  graph.addEventListener("pointermove", (event) => {
    const index = Math.max(0, Math.min(29, Math.round(event.offsetX / graph.clientWidth * 29)));
    const date = new Date(Date.parse(through) - (29 - index) * 86400000);
    graph.title = dateFormat.format(date) + " UTC · +" + format.format(history[index]);
  });
  return graph;
}

function projectRow(project, index, through) {
  const [owner, name] = project.name.split("/");
  const row = element("tr");
  const identity = element("div", "", "project");
  const avatar = element("span", owner.slice(0, 2).toUpperCase(), "avatar");
  avatar.setAttribute("aria-hidden", "true");
  const details = element("div");
  const repo = link("", repoUrl(project.name));
  repo.className = "repo-name";
  repo.append(element("span", owner + " / ", "repository-owner"), name);
  details.append(repo);
  if (project.arxiv) {
    const paper = link("arXiv ↗", "https://arxiv.org/abs/" + encodeURIComponent(project.arxiv));
    paper.className = "paper-link";
    details.append(paper);
  }
  details.append(element("div", project.about, "about"));
  const button = element("button", t("View trends", "查看趋势"), "view-details");
  button.setAttribute("aria-label", t("View trends for ", "查看趋势 · ") + project.name);
  button.addEventListener("click", () => showDetails(project, through));
  const metadata = element("div", "", "project-meta");
  if (project.language) metadata.append(element("span", project.language));
  if (project.release) {
    const tag = project.release.tag;
    metadata.append(link(tag + " ↗", repoUrl(project.name) + "/releases/tag/" + encodeURIComponent(tag)));
  }
  metadata.append(button);
  details.append(metadata);
  identity.append(avatar, details);
  const projectCell = element("td");
  projectCell.append(identity);
  const category = element("td", "", "category-cell");
  category.append(element("span", categoryName(project.category), "category"));
  const count = gain(project, state.days);
  const trend = element("td", "", "trend-cell");
  trend.append(sparkline(project.history, through));
  row.append(element("td", String(index + 1), "rank"), projectCell, category,
    element("td", count ? "+" + format.format(count) : "0", "number gain" + (count ? "" : " zero")),
    element("td", format.format(project.stars), "number"), trend);
  return row;
}

function paperItem(paper) {
  const item = element("li");
  item.append(element("p", paper.title));
  const metadata = element("div", "", "item-meta");
  metadata.append(link(paper.repo + " ↗", repoUrl(paper.repo)),
    link("arXiv " + paper.id + " ↗", "https://arxiv.org/abs/" + encodeURIComponent(paper.id)),
    element("span", paper.date));
  item.append(metadata);
  return item;
}

function releaseItem(project) {
  const { day, tag } = project.release;
  const item = element("li");
  item.append(element("p", project.name));
  const metadata = element("div", "", "item-meta");
  metadata.append(link(tag + " ↗", repoUrl(project.name) + "/releases/tag/" + encodeURIComponent(tag)),
    element("span", categoryName(project.category)), element("span", day + " UTC"));
  item.append(metadata);
  return item;
}

function reportUrl(edition, version) {
  return t("reports/", "reports/zh/") + edition + ".pdf" + (version ? "?v=" + encodeURIComponent(version) : "");
}

function reportItem(day, version) {
  const entry = element("li", "", "edition");
  const issued = dateFormat.format(new Date(day));
  const preview = link(t("View PDF ↗", "查看中文 PDF ↗"), reportUrl(day, version));
  preview.target = "_blank";
  preview.rel = "noopener";
  preview.className = "button";
  entry.append(element("strong", issued + t(" · Weekly report", " · 机器人开源周报")), preview);
  return entry;
}

function showDetails(project, through) {
  const modal = get("details");
  const body = get("detail-body");
  const title = element("h3", project.name);
  title.id = "detail-title";
  modal.setAttribute("aria-labelledby", title.id);
  const stats = element("dl", "", "stats");
  for (const days of [1, 7, 30, 0]) {
    const wrapper = element("div");
    wrapper.append(element("dt", days ? starsLabel(days) : t("All stars", "总星数")),
      element("dd", days ? "+" + format.format(gain(project, days)) : format.format(project.stars)));
    stats.append(wrapper);
  }
  const links = element("div", "", "item-meta");
  links.append(link("GitHub ↗", repoUrl(project.name)));
  if (project.arxiv) links.append(link("arXiv ↗", "https://arxiv.org/abs/" + project.arxiv));
  if (project.release) links.append(link(t("Release ", "版本 ") + project.release.tag + " ↗",
    repoUrl(project.name) + "/releases/tag/" + encodeURIComponent(project.release.tag)));
  const canvas = element("canvas");
  canvas.setAttribute("aria-label", t("New stars per day over the last 30 days", "近 30 天每日新增星数"));
  body.replaceChildren(element("span", categoryName(project.category), "category"), title, element("p", project.about),
    stats, element("p", t("Daily star events · 30 days", "每日新增星数 · 近 30 天")), canvas, links);
  modal.showModal();
  drawSeries(canvas, [project], through);
}

const colors = ["#b5fa45", "#5fc8ff", "#eb9eff"];
function drawSeries(canvas, projects, through) {
  const width = canvas.clientWidth;
  if (!width) return;
  const height = canvas.clientHeight;
  const ratio = window.devicePixelRatio || 1;
  canvas.width = width * ratio;
  canvas.height = height * ratio;
  const ctx = canvas.getContext("2d");
  ctx.scale(ratio, ratio);
  const max = Math.max(4, ...projects.flatMap((p) => p.history));
  const step = Math.ceil(max / 4);
  const x = (i) => 43 + i * (width - 76) / 29;
  const y = (n) => height - 26 - n / (4 * step) * (height - 40);
  ctx.font = "11px DM Sans, sans-serif";
  ctx.fillStyle = "#a6b6b8";
  ctx.textAlign = "right";
  for (let i = 0; i <= 4; i++) {
    const pos = y(i * step);
    ctx.fillText(format.format(i * step), 36, pos + 4);
    ctx.strokeStyle = "#34403f";
    ctx.beginPath();
    ctx.moveTo(42, pos);
    ctx.lineTo(width - 30, pos);
    ctx.stroke();
  }
  ctx.textAlign = "center";
  const label = new Intl.DateTimeFormat(document.documentElement.lang, { month: "short", day: "numeric", timeZone: "UTC" });
  for (const i of width < 480 ? [0, 14, 29] : [0, 7, 14, 21, 29]) {
    ctx.fillText(label.format(new Date(Date.parse(through) - (29 - i) * 86400000)), x(i), height - 5);
  }
  projects.forEach((project, index) => {
    ctx.strokeStyle = colors[index];
    ctx.lineWidth = 2.2;
    ctx.lineJoin = "round";
    ctx.beginPath();
    project.history.forEach((n, i) => ctx.lineTo(x(i), y(n)));
    ctx.stroke();
  });
}

const fieldGroups = [
  { label: "Learning", zh: "机器人学习", color: "#b5fa45", fields: ["Robot Learning", "VLA"] },
  { label: "Simulation & control", zh: "仿真与控制", color: "#37e2c1", fields: ["Simulation", "Planning & Control"] },
  { label: "Perception & driving", zh: "感知与驾驶", color: "#59baff", fields: ["SLAM & Vision", "Driving"] },
  { label: "Robot platforms", zh: "机器人平台", color: "#bc98ff", fields: ["Humanoids", "Legged", "Drones"] },
  { label: "Manipulation", zh: "机器人操作", color: "#ff9580", fields: ["Manipulation"] },
  { label: "General robotics", zh: "综合机器人技术", color: "#ffcb60", fields: ["Robotics"] },
];

function fieldMap(projects) {
  const totals = new Map();
  for (const p of projects) {
    const field = totals.get(p.category) || { name: p.category, stars: 0, prior: 0 };
    field.stars += gain(p, 7);
    field.prior += gain(p, 14) - gain(p, 7);
    totals.set(p.category, field);
  }
  const fields = [...totals.values()].sort((a, b) => b.stars - a.stars);
  const groups = new Map();
  const legend = get("field-legend");
  legend.replaceChildren();
  for (const group of fieldGroups) {
    const names = group.fields.filter(name => totals.has(name));
    if (!names.length) continue;
    const key = element("span", t(group.label, group.zh));
    key.style.setProperty("--field-color", group.color);
    key.title = names.map(categoryName).join(t(", ", "、"));
    legend.append(key);
    for (const name of names) groups.set(name, group);
  }
  const percent = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 1 });
  const root = get("fields");
  function split(items, parent, width, height) {
    if (items.length === 1) {
      const field = items[0];
      const tile = link("", "?lang=" + t("en", "zh") + "&category=" + encodeURIComponent(field.name) + "#leaderboard");
      const group = groups.get(field.name);
      const diff = field.stars - field.prior;
      const direction = diff > 0 ? "↑" : diff < 0 ? "↓" : "→";
      const change = field.prior ? direction + " " + percent.format(Math.abs(diff) / field.prior)
        : field.stars ? t("New", "新增") : "→ 0%";
      const stats = element("span", "", "field-stats");
      stats.append(element("b", "+" + format.format(field.stars)), element("span", change, "field-change"));
      tile.append(element("strong", categoryName(field.name)), stats);
      tile.style.setProperty("--field-color", group?.color || "#9db2c7");
      if (field === fields.at(-1) && fields.length % 2) tile.style.gridColumn = "1 / -1";
      tile.title = categoryName(field.name) + " · " + t(group?.label || "Other", group?.zh || "其他") + " · " +
        t(format.format(field.stars) + " new stars this week, " + format.format(field.prior) + " last week",
          "本周新增 " + format.format(field.stars) + " 颗星，上周新增 " + format.format(field.prior) + " 颗星");
      tile.setAttribute("aria-label", tile.title);
      parent.append(tile);
      return;
    }
    const total = items.reduce((sum, item) => sum + item.stars, 0);
    let left = 1;
    let value = items[0].stars;
    while (left < items.length - 1 && value + items[left].stars / 2 < total / 2) {
      value += items[left++].stars;
    }
    const horizontal = width > height;
    const fraction = total ? value / total : left / items.length;
    parent.style.flexDirection = horizontal ? "row" : "column";
    for (const [group, share] of [[items.slice(0, left), fraction], [items.slice(left), 1 - fraction]]) {
      const part = element("div");
      part.style.flexGrow = share;
      parent.append(part);
      split(group, part, horizontal ? width * share : width, horizontal ? height : height * share);
    }
  }
  root.replaceChildren();
  if (fields.length) split(fields, root, 1000, 460);
}

function setupInsights(data) {
  const choices = get("compare-picks");
  const byName = new Map(data.projects.map((p) => [p.name, p]));
  const leaders = [...data.projects].sort((a, b) => gain(b, 7) - gain(a, 7)).slice(0, 3);
  leaders.forEach((leader, index) => {
    const select = element("select");
    if (index) select.add(new Option("None", ""));
    for (const name of byName.keys()) select.add(new Option(name, name));
    select.value = leader.name;
    choices.append(select);
  });
  function compare() {
    const selected = [...choices.children].map((box) => byName.get(box.value)).filter(Boolean);
    const projects = [...new Set(selected)];
    drawSeries(get("comparison"), projects, data.through);
    get("chart-legend").replaceChildren(...projects.map((project, index) => {
      const label = link(project.name + " · +" + format.format(gain(project, 30)), repoUrl(project.name));
      label.style.color = colors[index];
      return label;
    }));
  }
  choices.addEventListener("change", compare);
  new ResizeObserver(compare).observe(get("comparison"));
}

function render(data) {
  const hash = location.hash.slice(1);
  const view = Object.hasOwn(views, hash) ? hash : "leaderboard";
  const leaderboard = view === "leaderboard";
  const [title, description] = t(views, viewsZh)[view];
  get("board-title").textContent = title;
  get("board-description").textContent = description;
  document.querySelectorAll("[data-view]").forEach((item) => {
    if (item.dataset.view === view) item.setAttribute("aria-current", "page");
    else item.removeAttribute("aria-current");
  });
  for (const id of ["modes", "windows", "categories", "languages"]) get(id).hidden = !leaderboard;
  const insights = view === "insights";
  get("insight-panel").hidden = !insights;
  get("controls").hidden = insights || view === "reports";
  get("shown").parentElement.hidden = insights;
  if (insights) {
    for (const id of ["results", "list", "status"]) get(id).hidden = true;
    return;
  }
  const placeholder = t(leaderboard ? "Search repositories" : "Search " + view,
    view === "papers" ? "搜索论文" : view === "releases" ? "搜索版本" : "搜索仓库");
  get("search").placeholder = placeholder;
  get("search").setAttribute("aria-label", placeholder);
  const query = get("search").value.trim().toLowerCase();
  const matches = (text) => text.toLowerCase().includes(query);

  let items;
  if (view === "reports") {
    items = data.reports;
  } else if (view === "papers") {
    items = data.papers.filter((p) => matches([p.title, p.repo, p.id].join(" ")));
  } else if (view === "releases") {
    items = data.projects.filter((p) => p.release && matches([p.name, p.category, data.fieldsZh?.[p.category], p.release.tag].join(" ")))
      .sort((a, b) => b.release.day.localeCompare(a.release.day) || a.name.localeCompare(b.name));
  } else {
    const category = get("categories").value;
    const language = get("languages").value;
    const today = Date.parse(data.date);
    items = data.projects.filter((p) =>
      (!category || p.category === category) &&
      (!language || p.language === language) &&
      matches([p.name, p.about, p.category, data.fieldsZh?.[p.category], p.language].join(" ")) &&
      (state.mode === "all" || (p.stars < 1000 && gain(p, 7) >= 10 &&
        (today - Date.parse(p.created)) / 86400000 < 180))
    ).sort((a, b) => gain(b, state.days) - gain(a, state.days) || b.stars - a.stars || a.name.localeCompare(b.name));
  }
  const visible = items.slice(0, state.limit);
  get("period-label").textContent = starsLabel(state.days);
  get("rows").replaceChildren(...(leaderboard ? visible.map((p, index) => projectRow(p, index, data.through)) : []));
  const itemRenderers = {
    papers: paperItem, releases: releaseItem,
    reports: day => reportItem(day, data.reportVersion),
  };
  get("list").replaceChildren(...(leaderboard ? [] : visible.map(itemRenderers[view])));
  get("results").hidden = !leaderboard || !items.length;
  get("list").hidden = leaderboard || !items.length;
  get("status").hidden = Boolean(items.length);
  get("status").textContent = query || leaderboard
    ? t("No results match your filters.", "没有符合筛选条件的结果。")
    : t("No entries in this snapshot.", "本期暂无内容。");
  get("shown").textContent = items.length
    ? t("Showing " + format.format(visible.length) + " of " + format.format(items.length),
        "已显示 " + format.format(visible.length) + " 条，共 " + format.format(items.length) + " 条") : "";
  get("more").hidden = visible.length === items.length;
}

const navigation = [...document.querySelectorAll("nav a, .hero .primary")];

function updateNavigation() {
  for (const anchor of navigation) {
    const url = new URL(location.href);
    url.searchParams.delete("q");
    url.searchParams.set("lang", t("en", "zh"));
    url.hash = anchor.hash;
    anchor.href = url.href;
  }
}

function updateUrl() {
  const params = new URLSearchParams({lang: t("en", "zh")});
  if (state.days !== 7) params.set("days", state.days);
  if (state.mode === "rising") params.set("mode", state.mode);
  if (get("categories").value) params.set("category", get("categories").value);
  if (get("languages").value) params.set("language", get("languages").value);
  if (get("search").value) params.set("q", get("search").value);
  const url = new URL(location.href);
  url.search = params.toString();
  history.replaceState(null, "", url);
  updateNavigation();
}

function restoreFilters() {
  const params = new URLSearchParams(location.search);
  const days = Number(params.get("days"));
  state.days = [1, 7, 30].includes(days) ? days : 7;
  state.mode = params.get("mode") === "rising" ? "rising" : "all";
  for (const [id, key] of [["categories", "category"], ["languages", "language"]]) {
    const select = get(id);
    select.value = params.get(key) || "";
    if (select.selectedIndex < 0) select.selectedIndex = 0;
  }
  get("search").value = params.get("q") || "";
  for (const attribute of ["days", "mode"]) {
    document.querySelectorAll("[data-" + attribute + "]").forEach((button) => {
      button.setAttribute("aria-pressed", String(button.dataset[attribute] === String(state[attribute])));
    });
  }
}

async function init() {
  setLanguage(preferredLanguage());
  get("locale").addEventListener("click", () => {
    const lang = t("zh", "en");
    try { localStorage.setItem("trending-language", lang); } catch { /* URL still works. */ }
    const url = new URL(location.href);
    url.searchParams.set("lang", lang);
    history.replaceState(null, "", url);
    setLanguage(lang);
  });
  try {
    const response = await fetch("data.json", { cache: "no-cache" });
    if (!response.ok) throw new Error("Unable to load the data");
    const data = await response.json();
    snapshot = data;
    setupInsights(data);
    const categories = [...new Set(data.projects.map((p) => p.category))].sort();
    for (const name of categories) get("categories").add(new Option(name, name));
    const languages = [...new Set(data.projects.map((p) => p.language).filter(Boolean))].sort();
    for (const name of languages) get("languages").add(new Option(name, name));
    restoreFilters();
    get("project-count").textContent = format.format(data.projects.length);
    get("category-count").textContent = categories.length;
    get("star-count").textContent = format.format(data.projects.reduce((sum, p) => sum + gain(p, 7), 0));
    get("updated").title = data.through + " UTC";
    document.querySelectorAll("[data-repo-link]").forEach((item) => {
      item.href = repoUrl(data.repository) + item.dataset.repoLink;
    });

    const reset = () => {
      state.limit = 15;
      updateUrl();
      render(data);
    };
    for (const [id, attribute] of [["windows", "days"], ["modes", "mode"]]) {
      get(id).addEventListener("click", (event) => {
        const button = event.target.closest("button");
        if (!button) return;
        state[attribute] = attribute === "days" ? Number(button.dataset.days) : button.dataset.mode;
        get(id).querySelectorAll("button").forEach((item) => item.setAttribute("aria-pressed", String(item === button)));
        reset();
      });
    }
    get("search").addEventListener("input", reset);
    get("categories").addEventListener("change", reset);
    get("languages").addEventListener("change", reset);
    get("more").addEventListener("click", () => { state.limit += 15; render(data); });
    function navigate() {
      restoreFilters();
      state.limit = 15;
      setLanguage(preferredLanguage());
      get("leaderboard").scrollIntoView();
    }
    for (const anchor of navigation) {
      anchor.addEventListener("click", event => {
        if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        if (anchor.href !== location.href) history.pushState(null, "", anchor.href);
        navigate();
      });
    }
    window.addEventListener("popstate", navigate);
    setLanguage(preferredLanguage());
    if (location.hash === "#methodology") {
      get("methodology").open = true;
      get("methodology").scrollIntoView();
    } else if (location.hash) {
      get("leaderboard").scrollIntoView();
    }
  } catch (error) {
    get("status").hidden = false;
    get("status").dataset.en = "The dataset failed to load. View the PDF for the latest rankings.";
    get("status").dataset.zh = "数据加载失败，请打开 PDF 查看最新排名。";
    get("status").textContent = t(get("status").dataset.en, get("status").dataset.zh);
    console.error(error);
  }
}

init();
