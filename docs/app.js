"use strict";

const get = (id) => document.getElementById(id);
const format = new Intl.NumberFormat("en-US");
const dateFormat = new Intl.DateTimeFormat("en", { month: "short", day: "numeric", timeZone: "UTC" });
const state = { days: 7, mode: "all", limit: 15 };
const views = {
  leaderboard: ["Leaderboard", "Ranked by new GitHub stars in complete UTC days."],
  papers: ["Papers with code", "GitHub links published in abstracts from the Robotics arXiv Digest."],
  releases: ["Recent releases", "GitHub releases published by tracked repositories in the past 30 days."],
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

function sparkline(history) {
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
  return graph;
}

function projectRow(project, index) {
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
  identity.append(avatar, details);
  const projectCell = element("td");
  projectCell.append(identity);
  const category = element("td", "", "category-cell");
  category.append(element("span", project.category, "category"));
  const count = gain(project, state.days);
  const trend = element("td", "", "trend-cell");
  trend.append(sparkline(project.history));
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
  for (const id of ["modes", "windows", "controls"]) get(id).hidden = !leaderboard;

  let items;
  if (view === "papers") {
    items = data.papers;
  } else if (view === "releases") {
    items = data.projects.filter((p) => p.release)
      .sort((a, b) => b.release.day.localeCompare(a.release.day) || a.name.localeCompare(b.name));
  } else {
    const query = get("search").value.trim().toLowerCase();
    const category = get("categories").value;
    const today = Date.parse(data.date);
    items = data.projects.filter((p) =>
      (!category || p.category === category) &&
      (!query || (p.name + " " + p.about).toLowerCase().includes(query)) &&
      (state.mode === "all" || (p.stars < 1000 && gain(p, 7) >= 10 &&
        (today - Date.parse(p.created)) / 86400000 < 180))
    ).sort((a, b) => gain(b, state.days) - gain(a, state.days) || b.stars - a.stars || a.name.localeCompare(b.name));
  }
  const visible = items.slice(0, state.limit);
  get("period-label").textContent = state.days + "D stars";
  get("rows").replaceChildren(...(leaderboard ? visible.map(projectRow) : []));
  get("list").replaceChildren(...(leaderboard ? [] : visible.map(view === "papers" ? paperItem : releaseItem)));
  get("results").hidden = !leaderboard || !items.length;
  get("list").hidden = leaderboard || !items.length;
  get("status").hidden = Boolean(items.length);
  get("status").textContent = leaderboard ? "No repositories match your filters." : "No entries in this snapshot.";
  get("shown").textContent = items.length ? "Showing " + format.format(visible.length) + " of " + format.format(items.length) : "";
  get("more").hidden = visible.length === items.length;
}

async function init() {
  try {
    const response = await fetch("data.json");
    if (!response.ok) throw new Error("Unable to load the data");
    const data = await response.json();
    const categories = [...new Set(data.projects.map((p) => p.category))].sort();
    for (const name of categories) get("categories").add(new Option(name, name));
    get("project-count").textContent = format.format(data.projects.length);
    get("category-count").textContent = categories.length;
    get("star-count").textContent = format.format(data.projects.reduce((sum, p) => sum + gain(p, 7), 0));
    get("updated").textContent = dateFormat.format(new Date(data.through)) + " UTC";
    get("updated").title = data.through + " UTC";
    document.querySelectorAll("[data-repo-link]").forEach((item) => {
      item.href = repoUrl(data.repository) + item.dataset.repoLink;
    });

    const reset = () => { state.limit = 15; render(data); };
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
    get("more").addEventListener("click", () => { state.limit += 15; render(data); });
    window.addEventListener("hashchange", () => {
      reset();
      get("leaderboard").scrollIntoView();
    });
    render(data);
    if (location.hash === "#papers" || location.hash === "#releases") get("leaderboard").scrollIntoView();
  } catch (error) {
    get("status").hidden = false;
    get("status").textContent = "The dataset failed to load. Open the weekly report for the latest rankings.";
    console.error(error);
  }
}

init();
