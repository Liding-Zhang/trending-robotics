"use strict";

const get = (id) => document.getElementById(id);
const format = new Intl.NumberFormat("en-US");
const dateFormat = new Intl.DateTimeFormat("en", { year: "numeric", month: "short", day: "numeric", timeZone: "UTC" });
const state = { days: 7, mode: "all", limit: 15 };
const views = {
  leaderboard: ["Leaderboard", "Ranked by new GitHub stars in complete UTC days."],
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
  const metadata = element("div", "", "project-meta");
  if (project.language) metadata.append(element("span", project.language));
  if (project.release) {
    const tag = project.release.tag;
    metadata.append(link(tag + " ↗", repoUrl(project.name) + "/releases/tag/" + encodeURIComponent(tag)));
  }
  if (metadata.childElementCount) details.append(metadata);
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
  const placeholder = leaderboard ? "Search repositories" : "Search " + view;
  get("search").placeholder = placeholder;
  get("search").setAttribute("aria-label", placeholder);
  const query = get("search").value.trim().toLowerCase();
  const matches = (text) => text.toLowerCase().includes(query);

  let items;
  if (view === "papers") {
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
  get("list").replaceChildren(...(leaderboard ? [] : visible.map(view === "papers" ? paperItem : releaseItem)));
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
    const response = await fetch("data.json");
    if (!response.ok) throw new Error("Unable to load the data");
    const data = await response.json();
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
    if (location.hash) get("leaderboard").scrollIntoView();
  } catch (error) {
    get("status").hidden = false;
    get("status").textContent = "The dataset failed to load. Open the weekly report for the latest rankings.";
    console.error(error);
  }
}

init();
