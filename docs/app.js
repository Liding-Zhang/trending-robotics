"use strict";

const get = (id) => document.getElementById(id);
const format = new Intl.NumberFormat("en-US");
const dateFormat = new Intl.DateTimeFormat("en", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
const state = { days: 7, mode: "all", limit: 15 };
const views = {
  leaderboard: ["Leaderboard", "Ranked by new GitHub stars in complete UTC days."],
  insights: ["Insights", "Compare project activity and explore the fields gaining attention."],
  reports: ["PDF reports", "Browse the seven most recent editions. Each covers seven complete UTC days."],
  papers: ["Papers with code", "GitHub links from the past 30 days of cs.RO abstracts in the Robotics arXiv Digest."],
  releases: ["Recent releases", "The latest release per project in the past 30 days, sorted by date."],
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
  graph.setAttribute("aria-label", "New stars on each of the last 30 days, oldest first: " + history.join(", "));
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
  const button = element("button", "View trends", "view-details");
  button.setAttribute("aria-label", "View trends for " + project.name);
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
  category.append(element("span", project.category, "category"));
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
    element("span", project.category), element("span", day + " UTC"));
  item.append(metadata);
  return item;
}

function reportUrl(edition, version) {
  return "reports/" + edition + ".pdf" + (version ? "?v=" + encodeURIComponent(version) : "");
}

function reportItem(day, version) {
  const entry = element("li", "", "edition");
  const issued = dateFormat.format(new Date(day));
  const preview = link("View PDF ↗", reportUrl(day, version));
  preview.target = "_blank";
  preview.rel = "noopener";
  preview.className = "button";
  entry.append(element("strong", issued + " · Weekly report"), preview);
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
    wrapper.append(element("dt", days ? days + "D stars" : "All stars"),
      element("dd", days ? "+" + format.format(gain(project, days)) : format.format(project.stars)));
    stats.append(wrapper);
  }
  const links = element("div", "", "item-meta");
  links.append(link("GitHub ↗", repoUrl(project.name)));
  if (project.arxiv) links.append(link("arXiv ↗", "https://arxiv.org/abs/" + project.arxiv));
  if (project.release) links.append(link("Release " + project.release.tag + " ↗",
    repoUrl(project.name) + "/releases/tag/" + encodeURIComponent(project.release.tag)));
  const canvas = element("canvas");
  canvas.setAttribute("aria-label", "New stars per day over the last 30 days");
  body.replaceChildren(element("span", project.category, "category"), title, element("p", project.about),
    stats, element("p", "Daily star events · 30 days"), canvas, links);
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
  const label = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" });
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
  { label: "Learning", color: "#b5fa45", fields: ["Robot Learning", "VLA"] },
  { label: "Simulation & control", color: "#37e2c1", fields: ["Simulation", "Planning & Control"] },
  { label: "Perception & driving", color: "#59baff", fields: ["SLAM & Vision", "Driving"] },
  { label: "Robot platforms", color: "#bc98ff", fields: ["Humanoids", "Legged", "Drones"] },
  { label: "Manipulation", color: "#ff9580", fields: ["Manipulation"] },
  { label: "General robotics", color: "#ffcb60", fields: ["Robotics"] },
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
    const key = element("span", group.label);
    key.style.setProperty("--field-color", group.color);
    key.title = names.join(", ");
    legend.append(key);
    for (const name of names) groups.set(name, group);
  }
  const percent = new Intl.NumberFormat("en", { style: "percent", maximumFractionDigits: 1 });
  const root = get("fields");
  function split(items, parent, width, height) {
    if (items.length === 1) {
      const field = items[0];
      const tile = link("", "?category=" + encodeURIComponent(field.name) + "#leaderboard");
      const group = groups.get(field.name);
      const diff = field.stars - field.prior;
      const direction = diff > 0 ? "↑" : diff < 0 ? "↓" : "→";
      const change = field.prior ? direction + " " + percent.format(Math.abs(diff) / field.prior)
        : field.stars ? "New" : "→ 0%";
      const stats = element("span", "", "field-stats");
      stats.append(element("b", "+" + format.format(field.stars)), element("span", change, "field-change"));
      tile.append(element("strong", field.name), stats);
      tile.style.setProperty("--field-color", group?.color || "#9db2c7");
      if (field === fields.at(-1) && fields.length % 2) tile.style.gridColumn = "1 / -1";
      tile.title = field.name + " · " + (group?.label || "Other") + " · " +
        format.format(field.stars) + " new stars this week, " + format.format(field.prior) + " last week";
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
    select.setAttribute("aria-label", "Compare repository " + (index + 1));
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
  fieldMap(data.projects);
}

function render(data) {
  const hash = location.hash.slice(1);
  const view = Object.hasOwn(views, hash) ? hash : "leaderboard";
  const leaderboard = view === "leaderboard";
  const [title, description] = views[view];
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
  const placeholder = leaderboard ? "Search repositories" : "Search " + view;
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
    items = data.projects.filter((p) => p.release && matches([p.name, p.category, p.release.tag].join(" ")))
      .sort((a, b) => b.release.day.localeCompare(a.release.day) || a.name.localeCompare(b.name));
  } else {
    const category = get("categories").value;
    const language = get("languages").value;
    const today = Date.parse(data.date);
    items = data.projects.filter((p) =>
      (!category || p.category === category) &&
      (!language || p.language === language) &&
      matches([p.name, p.about, p.category, p.language].join(" ")) &&
      (state.mode === "all" || (p.stars < 1000 && gain(p, 7) >= 10 &&
        (today - Date.parse(p.created)) / 86400000 < 180))
    ).sort((a, b) => gain(b, state.days) - gain(a, state.days) || b.stars - a.stars || a.name.localeCompare(b.name));
  }
  const visible = items.slice(0, state.limit);
  get("period-label").textContent = state.days + "D stars";
  get("rows").replaceChildren(...(leaderboard ? visible.map((p, index) => projectRow(p, index, data.through)) : []));
  const itemRenderers = {
    papers: paperItem, releases: releaseItem,
    reports: day => reportItem(day, data.reportVersion),
  };
  get("list").replaceChildren(...(leaderboard ? [] : visible.map(itemRenderers[view])));
  get("results").hidden = !leaderboard || !items.length;
  get("list").hidden = leaderboard || !items.length;
  get("status").hidden = Boolean(items.length);
  get("status").textContent = query || leaderboard ? "No results match your filters." : "No entries in this snapshot.";
  get("shown").textContent = items.length ? "Showing " + format.format(visible.length) + " of " + format.format(items.length) : "";
  get("more").hidden = visible.length === items.length;
}

function updateUrl() {
  const params = new URLSearchParams();
  if (state.days !== 7) params.set("days", state.days);
  if (state.mode === "rising") params.set("mode", state.mode);
  if (get("categories").value) params.set("category", get("categories").value);
  if (get("languages").value) params.set("language", get("languages").value);
  if (get("search").value) params.set("q", get("search").value);
  const url = new URL(location.href);
  url.search = params.toString();
  history.replaceState(null, "", url);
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
  try {
    const response = await fetch("data.json", { cache: "no-cache" });
    if (!response.ok) throw new Error("Unable to load the data");
    const data = await response.json();
    document.querySelector("a.report").href = reportUrl("latest", data.reportVersion);
    setupInsights(data);
    const categories = [...new Set(data.projects.map((p) => p.category))].sort();
    for (const name of categories) get("categories").add(new Option(name, name));
    const languages = [...new Set(data.projects.map((p) => p.language).filter(Boolean))].sort();
    for (const name of languages) get("languages").add(new Option(name, name));
    restoreFilters();
    get("project-count").textContent = format.format(data.projects.length);
    get("category-count").textContent = categories.length;
    get("star-count").textContent = format.format(data.projects.reduce((sum, p) => sum + gain(p, 7), 0));
    get("updated").textContent = dateFormat.format(new Date(data.through)) + " UTC";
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
    document.querySelectorAll("a[href^='#']").forEach((anchor) => {
      anchor.addEventListener("click", () => {
        const url = new URL(location.href);
        url.searchParams.delete("q");
        url.hash = anchor.hash;
        anchor.href = url.href;
      });
    });
    window.addEventListener("popstate", () => {
      restoreFilters();
      state.limit = 15;
      render(data);
      get("leaderboard").scrollIntoView();
    });
    render(data);
    if (location.hash === "#methodology") {
      get("methodology").open = true;
      get("methodology").scrollIntoView();
    } else if (location.hash) {
      get("leaderboard").scrollIntoView();
    }
  } catch (error) {
    get("status").hidden = false;
    get("status").textContent = "The dataset failed to load. View the PDF for the latest rankings.";
    console.error(error);
  }
}

init();
