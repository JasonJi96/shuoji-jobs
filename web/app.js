const SOURCE_LABELS = {
  linkedin: "LinkedIn",
  hiredly: "Hiredly",
  prosple: "Prosple",
  jobstreet: "Jobstreet",
  graduan: "Graduan",
};

const CATEGORY_LABELS = {
  hotel: "酒店",
  ota: "OTA",
  cruise: "邮轮",
  tourism: "旅游",
  events: "赛事",
  exhibition: "会展",
  tiktok: "TikTok",
};

const DATE_LABELS = {
  overlap: "与 2027年1月至7月重叠",
  unspecified: "日期未写明",
};

const sourceEl = document.querySelector("#source");
const categoryEl = document.querySelector("#category");
const freshEl = document.querySelector("#fresh");
const queryEl = document.querySelector("#query");
const listEl = document.querySelector("#list");
const countEl = document.querySelector("#count");
const statusEl = document.querySelector("#status");
const logEl = document.querySelector("#log");

let jobs = [];
let latestRun = null;

function safeUrl(value) {
  try {
    const parsed = new URL(value);
    if (parsed.protocol === "https:" || parsed.protocol === "http:") return parsed.href;
  } catch (error) {
    return "";
  }
  return "";
}

function formatDate(value) {
  if (!value) return "日期未知";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value).slice(0, 10);
  return new Intl.DateTimeFormat("zh-CN", {
    timeZone: "Asia/Shanghai",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(parsed);
}

function sourcesOf(job) {
  const listed = Array.isArray(job.sources) && job.sources.length ? job.sources : [job.source];
  return listed.filter(Boolean);
}

function isFresh(job) {
  if (!latestRun || !job.first_seen_at) return false;
  return job.first_seen_at >= latestRun.started_at;
}

function matches(job) {
  const sources = sourcesOf(job);
  if (sourceEl.value && !sources.includes(sourceEl.value)) return false;
  if (categoryEl.value && job.category !== categoryEl.value) return false;
  if (freshEl.checked && !isFresh(job)) return false;
  const query = queryEl.value.trim().toLowerCase();
  if (!query) return true;
  const haystack = [job.title, job.company, job.location, job.reason, job.location_note]
    .join(" ")
    .toLowerCase();
  return haystack.includes(query);
}

function pill(className, text) {
  const node = document.createElement("span");
  node.className = `pill ${className}`;
  node.textContent = text;
  return node;
}

function render() {
  const visible = jobs.filter(matches);
  countEl.textContent = jobs.length ? `显示 ${visible.length} / ${jobs.length}` : "";
  listEl.replaceChildren();
  if (!visible.length) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = jobs.length
      ? "没有符合当前筛选的岗位。"
      : "还没有岗位。打开上面的「手动跑一轮」，第一次会回溯近 30 天。";
    listEl.appendChild(empty);
    return;
  }
  for (const job of visible) {
    const card = document.createElement("article");
    card.className = "card";
    const title = document.createElement("h2");
    const href = safeUrl(job.url);
    if (href) {
      const link = document.createElement("a");
      link.href = href;
      link.target = "_blank";
      link.rel = "noreferrer";
      link.textContent = job.title || "未命名岗位";
      title.appendChild(link);
    } else {
      title.textContent = job.title || "未命名岗位";
    }
    const meta = document.createElement("p");
    meta.className = "meta";
    const place = job.location_note === "地点未标明" ? "地点未标明" : (job.location || "地点未标明");
    meta.textContent = [job.company || "公司未标明", place, `发布 ${formatDate(job.posted_at)}`].join(" · ");
    const reason = document.createElement("p");
    reason.className = "reason";
    reason.textContent = job.reason || "";
    const pills = document.createElement("div");
    pills.className = "pills";
    pills.appendChild(pill(job.category || "", CATEGORY_LABELS[job.category] || job.category || "未分类"));
    for (const source of sourcesOf(job)) {
      pills.appendChild(pill("", SOURCE_LABELS[source] || source));
    }
    pills.appendChild(pill("", DATE_LABELS[job.date_fit] || "日期未写明"));
    if (isFresh(job)) pills.appendChild(pill("fresh", "本轮新发现"));
    card.append(title, meta, reason, pills);
    if (job.excerpt) {
      const excerpt = document.createElement("p");
      excerpt.className = "excerpt";
      excerpt.textContent = job.excerpt;
      card.appendChild(excerpt);
    }
    listEl.appendChild(card);
  }
}

function renderLog() {
  if (!latestRun) {
    logEl.hidden = true;
    return;
  }
  logEl.hidden = false;
  logEl.replaceChildren();
  const heading = document.createElement("p");
  heading.textContent = `上次扫描 ${formatDate(latestRun.finished_at)} · 回溯 ${latestRun.lookback_days} 天`;
  const list = document.createElement("ul");
  const sources = latestRun.sources || {};
  for (const [name, report] of Object.entries(sources)) {
    const item = document.createElement("li");
    const label = SOURCE_LABELS[name] || name;
    const error = report.error ? `，失败：${report.error}` : "";
    item.textContent = `${label}：抓到 ${report.fetched}，留下 ${report.kept}${error}`;
    list.appendChild(item);
  }
  logEl.append(heading, list);
}

async function load() {
  try {
    const [jobsResponse, stateResponse] = await Promise.all([
      fetch("data/jobs.json"),
      fetch("data/state.json"),
    ]);
    if (!jobsResponse.ok) throw new Error("读不到岗位数据");
    const payload = await jobsResponse.json();
    jobs = Array.isArray(payload) ? payload : (payload.jobs || []);
    if (stateResponse.ok) {
      const state = await stateResponse.json();
      const runs = state.runs || [];
      latestRun = runs.length ? runs[runs.length - 1] : null;
      const when = state.last_success_at ? formatDate(state.last_success_at) : "还没有成功跑过";
      statusEl.textContent = `上次成功 ${when}`;
    } else {
      statusEl.textContent = `已载入 ${jobs.length} 个岗位`;
    }
    renderLog();
    render();
  } catch (error) {
    statusEl.textContent = "读不到数据。在 web 目录里运行 python3 -m http.server 后再打开，或等 GitHub Pages 部署完成。";
    listEl.replaceChildren();
  }
}

for (const element of [sourceEl, categoryEl, freshEl, queryEl]) {
  element.addEventListener("input", render);
}

load();
