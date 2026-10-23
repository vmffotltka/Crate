// CRATE 웹 프론트엔드 (F2013). 서버와는 /api/* (api/schemas.py) 로만 통신한다.

const $ = (sel, el = document) => el.querySelector(sel);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const safeUrl = (u) => (/^https?:\/\//i.test(u || "") ? esc(u) : "#");

// 브라우저 저장소는 편의용(대화 · 설정 기억). 막혀 있어도 앱은 그대로 동작한다.
const store = {
  get(key, fallback) {
    try { const v = localStorage.getItem(`crate:${key}`); return v ? JSON.parse(v) : fallback; } catch { return fallback; }
  },
  set(key, value) {
    try { localStorage.setItem(`crate:${key}`, JSON.stringify(value)); } catch { /* 무시 */ }
  },
};

// ---------------------------------------------------------------- 아이콘 · 상수
const ICON = {
  chat: '<svg viewBox="0 0 24 24"><path d="M4 5h16v11H9l-5 4z"/><path d="M8 10h8M8 13h5"/></svg>',
  headphones: '<svg viewBox="0 0 24 24"><path d="M4 15v-3a8 8 0 0 1 16 0v3"/><rect x="3" y="14" width="5" height="6" rx="2"/><rect x="16" y="14" width="5" height="6" rx="2"/></svg>',
  check: '<svg viewBox="0 0 24 24"><path d="m5 12 4.5 4.5L19 7"/></svg>',
  fact: '<svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="3"/><path d="m8 12 3 3 5-6"/></svg>',
  compare: '<svg viewBox="0 0 24 24"><circle cx="8" cy="12" r="5"/><circle cx="16" cy="12" r="5"/></svg>',
  person: '<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="3.5"/><path d="M5 20a7 7 0 0 1 14 0"/></svg>',
  vinyl: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8.5"/><circle cx="12" cy="12" r="2.5"/><path d="M12 3.5a8.5 8.5 0 0 1 6 2.5"/></svg>',
  user: '<svg viewBox="0 0 24 24"><circle cx="12" cy="8" r="4"/><path d="M4 20a8 8 0 0 1 16 0"/></svg>',
  arrow: '<svg viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
  ext: '<svg viewBox="0 0 24 24"><path d="M14 5h5v5M19 5l-8 8M18 14v5H5V6h5"/></svg>',
  warn: '<svg viewBox="0 0 24 24"><path d="M12 4 2.5 20h19z"/><path d="M12 10v4M12 17h.01"/></svg>',
  notes: '<svg viewBox="0 0 24 24"><path d="M6 4h9l3 3v13H6z"/><path d="M9 11h6M9 15h6"/></svg>',
  tree: '<svg viewBox="0 0 24 24"><circle cx="6" cy="6" r="2"/><circle cx="18" cy="12" r="2"/><circle cx="6" cy="18" r="2"/><path d="M8 6h4v12H8M12 12h4"/></svg>',
  refresh: '<svg viewBox="0 0 24 24"><path d="M20 11a8 8 0 1 0-2.3 5.7"/><path d="M20 5v6h-6"/></svg>',
  close: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18"/></svg>',
};
const DISC = '<svg class="brand-disc" viewBox="0 0 64 64" aria-hidden="true"><circle cx="32" cy="32" r="29" class="disc"/><circle cx="32" cy="32" r="23" class="groove"/><circle cx="32" cy="32" r="18" class="groove"/><path d="M10 20 A25 25 0 0 1 24 8" class="shine"/><circle cx="32" cy="32" r="10.5" class="label"/><circle cx="32" cy="32" r="2.4" class="hole"/></svg>';

const MODES = {
  qa: { label: "질의응답", icon: ICON.chat, desc: "앨범에 대해 묻고, 수집한 문서를 근거로 답을 받습니다.", ph: (t) => `${t}에 대해 무엇이든 물어보세요` },
  guide: { label: "청취 가이드", icon: ICON.headphones, desc: "처음 듣는 사람을 위한 배경 · 사운드 · 감상 포인트를 근거와 함께 정리합니다.", ph: () => "원하는 가이드 방향을 적어 주세요 (예: 샘플 위주로)" },
  factcheck: { label: "사실 판정", icon: ICON.fact, desc: "소문이나 기록이 사실인지 문서 근거로 판정합니다.", ph: () => "판정할 주장을 적어 주세요" },
  person: { label: "아티스트 질문", icon: ICON.person, desc: "인물 문서와 참여 앨범 문서를 근거로 답합니다. 앞 대화를 이어서 물을 수 있습니다.", ph: (t) => `${t}에 대해 무엇이든 물어보세요` },
  sample: { label: "샘플 질문", icon: ICON.vinyl, desc: "이 원곡 문서와, 원곡을 쓴 곡 · 앨범 문서를 근거로 답합니다.", ph: () => "이 샘플에 대해 물어보세요" },
  compare: { label: "앨범 비교", icon: ICON.compare, desc: "다른 앨범과 나란히 놓고 프로듀서 · 샘플 · 주제 · 평가를 근거로 비교합니다.", ph: () => "비교할 관점을 적어 주세요 (비워 두면 전반 비교)" },
};
const SOURCE = { meta: "앨범 메타데이터", wikipedia: "위키백과", musicbrainz: "MusicBrainz" };
const VERDICT = { "사실": "v-true", "거짓": "v-false", "일부 사실": "v-partial", "확인 불가": "v-unknown" };
const LANG = { ko: "한국어", en: "영어" };
const DIG_EXAMPLES = ["90년대 이스트코스트 붐뱁 앨범", "재즈 샘플을 적극적으로 쓴 앨범", "닥터 드레가 프로듀싱한 웨스트코스트 앨범", "2010년대에 나온 래퍼의 데뷔 앨범", "그래미 최우수 랩 앨범 수상작"];

// 앨범마다 고정된 슬리브 색 (ID 해시)
const PALETTE = [["#d9480f", "#5c1d07"], ["#7c3aed", "#2e1065"], ["#0f766e", "#042f2e"], ["#b45309", "#3b1503"], ["#be123c", "#4c0519"],
  ["#1d4ed8", "#172554"], ["#4d7c0f", "#1a2e05"], ["#a16207", "#3d1f05"], ["#475569", "#0f172a"], ["#9d174d", "#500724"]];
const hash = (s) => { let h = 2166136261; for (const c of s) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return h >>> 0; };

const colorsOf = (id) => PALETTE[hash(id) % PALETTE.length];
const initials = (title) =>
  title.replace(/[^\p{L}\p{N} ]/gu, " ").split(/\s+/).filter(Boolean).slice(0, 2).map((w) => [...w][0]).join("").toUpperCase() || "♪";

// 턴테이블: 레코드 · 라벨 · 스트로브(data-spin)만 돌고 반사광 · 스핀들 · 톤암은 고정
function turntable(item, { mark = null, size = "md", colors = null, extra = "" } = {}) {
  const [c1, c2] = colors ?? colorsOf(item.id);
  const text = mark ?? initials(item.title);
  const ms = Math.min(0.082, 0.16 / Math.max(2, [...text].length)).toFixed(3); // 글자가 길면 줄여 스핀들 위에만 놓이게
  // 커버가 있으면 라벨에 커버를 얹어 픽처 레이블처럼 (이미지를 못 불러오면 아래 색 그라디언트가 그대로 보인다)
  const cover = item.cover ? `;--cover:url('${safeUrl(item.cover)}')` : "";
  return `<div class="turntable tt-${size} ${extra}${cover ? " has-cover" : ""}" style="--c1:${c1};--c2:${c2};--ms:${ms}${cover}" aria-hidden="true">
    <span class="tt-led"></span>
    <div class="tt-platter">
      <div class="tt-spin" data-spin><div class="tt-rim"></div>
        <div class="tt-record"><div class="tt-label"><b>${esc(text)}</b><small>SIDE A · 33⅓</small></div></div>
      </div>
      <div class="tt-sheen"></div><div class="tt-spindle"></div>
    </div>
    <svg class="tt-arm" viewBox="0 0 160 160">
      <circle class="tt-rest" cx="140" cy="96" r="4.5"/>
      <g class="tt-swing"><g class="tt-track">
        <rect class="tt-weight" x="128" y="4" width="16" height="13" rx="3"/>
        <path class="tt-tube" d="M136 17 L136 28 L139 104 L131 121"/>
        <rect class="tt-head" x="122" y="118" width="14" height="9" rx="2" transform="rotate(24 129 122)"/>
        <path class="tt-needle" d="M126 125 l-1.5 3"/>
      </g></g>
      <circle class="tt-pivot" cx="136" cy="24" r="6.5"/>
    </svg>
  </div>`;
}

// 실제 커버(Cover Art Archive). 못 불러오면 그 자리에서 생성 슬리브로 되돌린다.
const COVER_FALLBACK = "this.parentElement.classList.remove('has-cover');this.remove()";

function sleeve(item, size = "sm", spinning = false) {
  const [c1, c2] = colorsOf(item.id);
  const mark = initials(item.title);
  const src = size === "lg" ? item.cover_large || item.cover : item.cover;
  const img = src ? `<img class="cover" src="${safeUrl(src)}" alt="" loading="lazy" decoding="async" onload="this.classList.add('loaded')" onerror="${COVER_FALLBACK}">` : "";
  return `<div class="sleeve sleeve-${size}${src ? " has-cover" : ""}${spinning ? " spinning" : ""}" style="--c1:${c1};--c2:${c2}" aria-hidden="true">
    ${img}<span class="sleeve-mark">${esc(mark)}</span><span class="sleeve-year">${esc(item.year ?? "")}</span><div class="vinyl"><span></span></div></div>`;
}

// ---------------------------------------------------------------- 상태
const state = {
  view: "archive",
  items: [],
  status: null,
  itemId: null,
  compareWith: null,   // 앨범 비교 모드에서 고른 두 번째 앨범
  subject: null,       // 인물 · 샘플 원곡 대화일 때 {kind, key, id, data}
  detail: null,
  mode: "qa",
  chats: store.get("chats", {}),
  chatMeta: store.get("chatMeta", {}),  // { 대상ID: {kind, title, sub, at} } — 왼쪽 '대화' 목록용 (제목 · 마지막 질문 시각)
  railTab: store.get("railTab", "crate"),        // { 앨범ID: [메시지] } — 앨범별로 대화를 나눠 보관 (F2009)
  prefs: store.get("prefs", { top_k: null, search_type: null }),
  active: null,                          // 라이너 노트에 펼친 답변 (메시지 인덱스)
  notesTab: "cited",
  busy: false,
};
const chat = () => (state.chats[state.itemId] ??= []);
const saveChats = () => { store.set("chats", state.chats); store.set("chatMeta", state.chatMeta); renderChatList(); };

// ---------------------------------------------------------------- API
class ApiError extends Error {
  constructor(message, payload = {}) { super(message); this.payload = payload; }
}

async function api(path, options = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...options });
  let body = null;
  try { body = await res.json(); } catch { /* 본문 없음 */ }
  if (!res.ok) throw new ApiError(errorMessage(res.status, body), body || {});
  return body;
}

// 브라우저가 서버에 닿지 못한 경우(fetch 실패) · 응답이 끊긴 경우 · 서버가 '잠깐의 장애'로 알린 경우는 다시 시도할 만하다
const isRetryable = (e) => {
  if (e instanceof TypeError) return true;                       // fetch 실패 (서버에 닿지 못함)
  if (e?.payload?.kind) return e.payload.kind === "retryable";   // 서버가 오류 종류를 알려 주면 그대로 따른다
  return /끊겼|연결하지 못|응답하지 않/.test(e?.message || "");     // 스트림이 끊긴 경우 등
};
const friendlyError = (e) => (e instanceof TypeError ? "서버에 연결하지 못했습니다. 네트워크와 서버가 켜져 있는지 확인한 뒤 다시 시도해 주세요." : e.message);

function errorMessage(status, body) {
  if (body?.error) return body.error;
  if (status === 422) return "입력값을 확인해 주세요.";
  return `요청을 처리하지 못했습니다 (${status}).`;
}

// POST + SSE: 중간 이벤트(progress · evidence · token)는 handlers 로, result 이벤트는 반환값으로
async function streamPost(path, payload, handlers) {
  const on = typeof handlers === "function" ? { progress: handlers } : handlers;
  const res = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
  if (!res.ok) {
    let body = null;
    try { body = await res.json(); } catch { /* 무시 */ }
    throw new ApiError(errorMessage(res.status, body), body || {});
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let result = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let cut;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, cut);
      buffer = buffer.slice(cut + 2);
      const event = /^event: (.*)$/m.exec(raw)?.[1];
      const data = JSON.parse(/^data: (.*)$/m.exec(raw)?.[1] ?? "{}");
      if (event === "result") result = data;
      else if (event === "progress") on.progress?.(data.message);
      else if (event === "evidence") on.evidence?.(data.evidence);
      else if (event === "token") on.token?.(data.text);
      else if (event === "error") throw new ApiError(data.error, data);
    }
  }
  if (!result) throw new ApiError("응답이 중간에 끊겼습니다. 다시 시도해 주세요.");
  return result;
}

// ---------------------------------------------------------------- 마크다운 (HTML 은 먼저 이스케이프)
function inline(text) {
  return esc(text)
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/(^|[^*])\*([^*\n]+)\*(?!\*)/g, "$1<em>$2</em>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>')
    .replace(/\[근거\s*(\d+(?:\s*[,，]\s*\d+)*)\]/g, (_, nums) =>
      nums.split(/[,，]/).map((n) => `<button type="button" class="cite" data-n="${n.trim()}">근거 ${n.trim()}</button>`).join(""));
}

function markdown(text) {
  // 모델이 소제목을 앞 문장에 붙여 쓰면("…[근거 7]### 소제목") 줄을 나눠 소제목으로 보이게 한다
  const blocks = String(text || "").replace(/\r/g, "").replace(/([^\n#])[ \t]*(#{2,4}[ \t]+\S)/g, "$1\n\n$2").split(/\n{2,}/);
  return blocks.map((block) => {
    const lines = block.split("\n").filter((l) => l.trim());
    if (!lines.length) return "";
    const h = /^(#{2,4})\s+(.*)$/.exec(lines[0]);
    if (h && lines.length === 1) return `<h${h[1].length === 2 ? 3 : 4}>${inline(h[2])}</h${h[1].length === 2 ? 3 : 4}>`;
    if (h) return `<h3>${inline(h[2])}</h3>` + markdown(lines.slice(1).join("\n"));
    if (lines.every((l) => /^\s*\|/.test(l))) {   // 표
      const rows = lines.filter((l) => !/^\s*\|?\s*:?-{3,}/.test(l)).map((l) => l.trim().replace(/^\||\|$/g, "").split("|").map((c) => c.trim()));
      const [head, ...body] = rows;
      return `<div class="table-wrap"><table><thead><tr>${head.map((c) => `<th>${inline(c)}</th>`).join("")}</tr></thead>
        <tbody>${body.map((r) => `<tr>${r.map((c) => `<td>${inline(c)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    }
    if (lines.every((l) => /^\s*[-*]\s+/.test(l))) return `<ul>${lines.map((l) => `<li>${inline(l.replace(/^\s*[-*]\s+/, ""))}</li>`).join("")}</ul>`;
    if (lines.every((l) => /^\s*\d+[.)]\s+/.test(l))) return `<ol>${lines.map((l) => `<li>${inline(l.replace(/^\s*\d+[.)]\s+/, ""))}</li>`).join("")}</ol>`;
    return `<p>${lines.map(inline).join("<br>")}</p>`;
  }).join("");
}

// ---------------------------------------------------------------- 상태 표시 (F2012)
async function loadStatus() {
  try {
    state.status = await api("/api/status");
  } catch {
    state.status = { blocking: { kind: "error", message: "서버에 연결하지 못했습니다.", command: "uvicorn api.server:app --port 8000" } };
  }
  const s = state.status;
  const pill = $("#statusPill");
  pill.className = `status-pill ${s.blocking ? "warn" : "ok"}`;
  pill.querySelector("span").textContent = s.blocking ? "설정 필요" : `색인 ${s.meta_indexed}/${s.items} · 청크 ${Number(s.doc_chunks).toLocaleString()}`;
  const banner = $("#banner");
  if (s.blocking) {
    banner.innerHTML = `${ICON.warn}<strong>${esc(s.blocking.message)}</strong>` +
      (s.blocking.command ? `<code>${esc(s.blocking.command)}</code><button type="button" id="copyCmd">복사</button>` : "") +
      (s.blocking.kind === "no_key" ? '<code>cp .env.example .env</code>' : "");
    banner.hidden = false;
    document.body.classList.add("has-banner");
    $("#copyCmd")?.addEventListener("click", (e) => {
      navigator.clipboard?.writeText(s.blocking.command).then(() => { e.target.textContent = "복사됨"; });
    });
  } else {
    banner.hidden = true;
    document.body.classList.remove("has-banner");
  }
  syncComposer();
}

// ---------------------------------------------------------------- 크레이트 (앨범 목록)
// 앨범이 수천 장이라 한 번에 다 그리지 않고 PAGE 장씩 늘려 간다(유명한 앨범부터 정렬되어 있음)
const ALBUM_PAGE = 120;
let albumLimit = ALBUM_PAGE;

// 정렬 · 연대 · 스타일 · 지역 (묶음마다 하나씩 고른다 — 예: 동부 + 갱스터)
const railFilter = { sort: "pop", decade: "", style: "", region: "", ...store.get("railFilter", {}) };
let tagCatalog = [];

const SORTS = {
  pop: (a, b) => a._rank - b._rank,                                        // 서버가 인지도(위키 언어판 수) 순으로 준다
  new: (a, b) => (b.year ?? -1) - (a.year ?? -1) || a._rank - b._rank,
  old: (a, b) => (a.year ?? 9999) - (b.year ?? 9999) || a._rank - b._rank,
  title: (a, b) => a.title.localeCompare(b.title, "en", { sensitivity: "base" }),
};

function renderTagChips() {
  const groups = [["style", "스타일"], ["region", "지역"]];
  const active = railFilter.style || railFilter.region || railFilter.decade;
  $("#tagChips").innerHTML = groups.map(([g, label]) => `<div class="tag-row"><span class="tag-group">${label}</span>
      ${tagCatalog.filter((t) => t.group === g && t.count).map((t) => `<button type="button" class="tag-chip" data-group="${g}" data-tag="${esc(t.key)}"
        aria-pressed="${railFilter[g] === t.key}">${esc(t.label)}<small>${nf(t.count)}</small></button>`).join("")}</div>`).join("") +
    (active ? '<button type="button" class="tag-clear" id="tagClear">필터 해제</button>' : "");
  $("#albumSort").value = railFilter.sort;
  $("#albumDecade").value = railFilter.decade;
}

function setRailFilter(patch) {
  Object.assign(railFilter, patch);
  store.set("railFilter", railFilter);
  renderTagChips();
  renderAlbumList({ reset: true });
}

function renderAlbumList({ reset = false } = {}) {
  if (reset) albumLimit = ALBUM_PAGE;
  const q = $("#albumSearch").value.trim().toLowerCase();
  const { decade, style, region, sort } = railFilter;
  const list = state.items.filter((it) =>
    (!q || `${it.title} ${it.title_ko ?? ""} ${it.artists.join(" ")}`.toLowerCase().includes(q))
    && (!decade || (it.year && Math.floor(it.year / 10) * 10 === Number(decade)))
    && (!style || it.tags?.includes(style))
    && (!region || it.tags?.includes(region))).sort(SORTS[sort] || SORTS.pop);
  const filtered = q || decade || style || region;
  // 선택한 앨범은 목록 범위 밖이어도 보이도록 앞에 둔다
  let shown = list.slice(0, albumLimit);
  const current = state.itemId && list.find((it) => it.id === state.itemId);
  if (current && !shown.includes(current)) shown = [current, ...shown];
  const rest = list.length - shown.length;
  $("#albumCount").textContent = (filtered ? list.length : state.items.length).toLocaleString();
  $("#railTabCrate").title = filtered ? `조건에 맞는 앨범 ${list.length.toLocaleString()} / ${state.items.length.toLocaleString()}장` : `앨범 ${state.items.length.toLocaleString()}장`;
  $("#albumList").innerHTML = list.length
    ? shown.map((it) => `<li><button class="album-item" data-id="${esc(it.id)}" aria-current="${it.id === state.itemId}">
        ${sleeve(it, "sm")}<span class="meta"><span class="t">${esc(it.title)}</span><span class="a">${esc(it.artists.join(", "))} · ${esc(it.year ?? "")}</span></span>
      </button></li>`).join("") +
      (rest > 0 ? `<li><button type="button" class="list-more" id="albumMore">${Math.min(rest, ALBUM_PAGE)}장 더 보기 <small>남은 ${rest.toLocaleString()}장</small></button></li>` : "")
    : '<li class="list-empty">일치하는 앨범이 없습니다.</li>';
}

// ---------------------------------------------------------------- 첫 화면
async function renderLanding() {
  const featured = await api("/api/featured?k=12").catch(() => []);
  const ticker = state.items.slice(0, 28).map((it) =>
    `<button type="button" data-album="${esc(it.id)}" tabindex="-1">${esc(it.title)}<small>${esc(it.artists[0])}</small></button>`).join("");
  $("#landing").innerHTML = `
    <div class="landing-hero">
      <div>
        <p class="eyebrow">Foreign hip-hop · evidence first</p>
        <h1 class="display">근거로 말하는<br>외국 힙합 아카이브</h1>
        <p class="lede">앨범 ${state.items.length.toLocaleString()}장의 메타데이터와, 질문할 때마다 모으는 위키백과 · MusicBrainz 문서를 근거로 답합니다. 모든 답에는 출처가 붙고, 문서로 확인되지 않는 건 모른다고 말합니다.</p>
        <aside class="name-note" aria-label="CRATE 라는 이름">
          <b>crate <small>/kreɪt/ · 크레이트</small></b>
          <p>LP 를 담는 레코드 상자. 프로듀서들이 샘플을 찾아 상자를 뒤지던 것(<i>crate digging</i>)처럼, 앨범 ${state.items.length.toLocaleString()}장을 근거와 함께 뒤져 봅니다.</p>
        </aside>
      </div>
      ${turntable({ id: "crate", title: "CRATE" }, { mark: "CRATE", size: "lg", colors: ["#d9480f", "#5c1d07"], extra: "on idle-spin" })}
    </div>
    <div class="ticker" aria-label="크레이트에 있는 앨범"><div class="ticker-track">${ticker}${ticker}</div></div>
    <div class="features">
      ${Object.values(MODES).map((m) => `<div class="feature">${m.icon}<h3>${m.label}</h3><p>${m.desc}</p></div>`).join("")}
    </div>
    <div class="section-title"><h2>오늘의 크레이트</h2><span>인지도 상위 앨범 중 매일 열두 장 · ${matchMedia("(hover: none)").matches ? "판을 눌러 열어 보세요" : "판에 마우스를 올려 꺼내 보세요"}</span></div>
    ${crateBox(featured)}`;
  bindCrate();
}

// ---------------------------------------------------------------- 오늘의 크레이트: 나무 상자에 꽂힌 레코드를 뒤적이는 화면
function crateBox(items) {
  if (!items.length) return "";
  const no = String(new Date().getDate()).padStart(2, "0");
  return `<div class="crate-scene">
    <div class="crate" role="list" aria-label="오늘의 크레이트 앨범 ${items.length}장">
      <div class="crate-back" aria-hidden="true"></div>
      <div class="crate-records">${items.map((it, i) => `<button type="button" class="record" role="listitem" data-id="${esc(it.id)}" style="--i:${i}"
          aria-label="${esc(`${it.title} — ${it.artists.join(", ")}${it.year ? `, ${it.year}` : ""}`)}">${sleeve(it, "crate").replace('loading="lazy"', 'loading="eager"')}</button>`).join("")}</div>
      <div class="crate-front" aria-hidden="true">
        <span class="plank"></span><span class="plank"></span><span class="plank"></span>
        <span class="crate-mark crate-mark-l">Crate Record Co.</span><span class="crate-mark crate-mark-r">Est. MCMLXXIII</span>
        <span class="label-holder"><span class="label-card"><small>Hip · Hop · Records</small><b>N° ${no}</b></span></span>
        <span class="pull"></span>
        <span class="brace tl"></span><span class="brace tr"></span><span class="brace bl"></span><span class="brace br"></span>
      </div>
    </div>
    <div class="crate-caption" id="crateCaption" aria-live="polite"></div>
  </div>`;
}

function crateCaption(btn) {
  const it = state.items.find((x) => x.id === btn?.dataset.id);
  if (!it) return;
  $("#crateCaption").innerHTML = `<b>${esc(it.title)}</b><span>${esc(it.artists.join(", "))}${it.year ? ` · ${esc(it.year)}` : ""}</span>
    ${(it.genres || []).slice(0, 2).map((g) => `<span class="chip">${esc(g)}</span>`).join("")}<em>눌러서 앨범 열기 ${ICON.arrow}</em>`;
}

function bindCrate() {
  const box = $(".crate-records");
  if (!box) return;
  const pick = (e) => {
    const r = e.target.closest(".record");
    if (!r) return;
    box.querySelectorAll(".record.up").forEach((x) => x !== r && x.classList.remove("up"));
    r.classList.add("up");
    crateCaption(r);
  };
  box.addEventListener("mouseover", pick);
  box.addEventListener("focusin", pick);
  box.addEventListener("mouseleave", () => box.querySelectorAll(".record.up").forEach((x) => x.classList.remove("up")));
  crateCaption(box.querySelector(".record"));
}

function albumCard(it, reason = null) {
  return `<button class="card" data-id="${esc(it.id)}">
    ${sleeve(it, "md")}
    <h3>${esc(it.title)}</h3>
    <p class="by">${esc(it.artists.join(", "))} · ${esc(it.year ?? "")}</p>
    <div class="chips">${(it.genres || []).slice(0, 3).map((g) => `<span class="chip">${esc(g)}</span>`).join("")}</div>
    ${reason ? `<p class="reason">${ICON.check}<span>${esc(reason)}</span></p>` : ""}
    <span class="go">${reason ? "이 앨범과 대화하기" : "앨범 열기"} ${ICON.arrow}</span>
  </button>`;
}

// ---------------------------------------------------------------- 앨범 화면
async function openAlbum(id) {
  state.subject = null;
  if (SUBJECT_MODES.includes(state.mode)) state.mode = "qa";
  $("#albumView").classList.remove("missing");
  $("#listen").hidden = false;
  state.itemId = id;
  state.active = null;
  renderAlbumList();
  $("#landing").hidden = true;
  $("#albumView").hidden = false;
  try {
    state.detail = await api(`/api/items/${encodeURIComponent(id)}`);
  } catch (e) {   // 없는 앨범: 이전 앨범의 화면 · 대화가 남지 않게 대화 영역을 숨기고 돌아갈 곳만 보인다
    if (state.itemId !== id) return;
    state.detail = null;
    $("#crumbs").innerHTML = `<a class="back-btn" href="#/"><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>홈</a>`;
    $("#albumHero").innerHTML = `<div class="error-box">${esc(e.message)}</div>`;
    $("#albumView").classList.add("missing");
    return;
  }
  store.set("itemId", id);   // 실제로 있는 앨범만 '마지막으로 본 앨범'으로 기억한다
  const lastAnswer = chat().map((m, i) => (m.result ? i : -1)).filter((i) => i >= 0).pop();
  state.active = lastAnswer ?? null;
  renderHero();
  loadPreviews(id);
  loadLineage(id);
  loadRecs(id);
  renderModes();
  renderThread();
  renderNotes();
  $("#main").scrollTop = 0;
}

function renderHero(spinning = false) {
  if (state.subject) { renderSubjectHero(); return; }
  const d = state.detail;
  if (!d) return;
  const links = [
    d.urls.wiki_ko && `<a href="${safeUrl(d.urls.wiki_ko)}" target="_blank" rel="noopener">${ICON.ext}위키백과(한)</a>`,
    d.urls.wiki_en && `<a href="${safeUrl(d.urls.wiki_en)}" target="_blank" rel="noopener">${ICON.ext}위키백과(영)</a>`,
    d.urls.wikidata && `<a href="${safeUrl(d.urls.wikidata)}" target="_blank" rel="noopener">${ICON.ext}Wikidata</a>`,
  ].filter(Boolean).join("");
  const [c1, c2] = colorsOf(d.id);
  $("#albumView").style.setProperty("--c1", c1);  // 앨범 색으로 배경 조명
  $("#albumView").style.setProperty("--c2", c2);
  $("#crumbs").innerHTML = `<a class="back-btn" href="#/"><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>홈</a>
    <span class="path">${esc(d.artists.join(", "))} / <b>${esc(d.title)}</b></span>`;
  $("#albumHero").innerHTML = `
    ${sleeve(d, "lg", spinning)}
    <div class="info">
      <p class="eyebrow">${esc(d.album_type)} · ${esc(d.year ?? "")}</p>
      <h1>${esc(d.title)}</h1>
      <div class="sub"><b>${personLinks(d.artists, d.artist_ids)}</b>${d.labels.length ? ` · ${esc(d.labels[0])}` : ""}${d.producers.length ? ` · 프로듀서 ${personLinks(d.producers.slice(0, 4), d.producer_ids)}${d.producers.length > 4 ? " 외" : ""}` : ""}</div>
      <div class="chips">${d.genres.map((g) => `<span class="chip">${esc(g)}</span>`).join("")}</div>
      <div class="links">${links}</div>
    </div>`;
}

function renderModes() {
  const modes = Object.entries(MODES).filter(([k]) => (state.subject ? k === state.subject.kind : !SUBJECT_MODES.includes(k)));
  $("#modeTabs").innerHTML = modes.map(([k, m]) =>
    `<button class="mode-tab" role="tab" data-mode="${k}" aria-selected="${k === state.mode}">${m.icon}${m.label}</button>`).join("");
  $("#modeDesc").textContent = MODES[state.mode].desc;
  $("#albumView").dataset.mode = state.mode;   // 입력창 · 선택된 탭이 모드 색을 따른다
  syncComposer();   // 입력창 안내(첫 질문 / 이어서 묻기)
  renderSuggestions();
  renderComparePick();
}

// ---------------------------------------------------------------- 앨범 비교: 비교할 앨범 고르기
let compareOptions = null;   // "제목 — 아티스트 (연도)" → 앨범 ID (처음 열 때 한 번 만든다)

function compareLabel(it) { return `${it.title} — ${it.artists.join(", ")}${it.year ? ` (${it.year})` : ""}`; }

function renderComparePick() {
  const el = $("#comparePick");
  if (state.mode !== "compare" || !state.detail) { el.hidden = true; return; }
  if (state.compareWith === state.itemId) state.compareWith = null;
  const chosen = state.items.find((it) => it.id === state.compareWith);
  if (chosen) {
    el.innerHTML = `<span class="cp-label">${ICON.compare}비교할 앨범</span>
      <div class="cp-chosen">${sleeve(chosen, "sm")}<div><b>${esc(chosen.title)}</b><small>${esc(chosen.artists.join(", "))} · ${esc(chosen.year ?? "")}</small></div>
      <button type="button" class="ghost-btn" id="compareClear">바꾸기</button></div>`;
  } else {
    if (!compareOptions) compareOptions = new Map(state.items.map((it) => [compareLabel(it), it.id]));
    const decade = state.detail.year ? Math.floor(state.detail.year / 10) * 10 : null;
    const sameArtist = (state.detail.same_artist || []).slice(0, 3);
    const sameDecade = state.items.filter((it) => it.id !== state.itemId && !sameArtist.some((s) => s.id === it.id)
      && decade && it.year && Math.floor(it.year / 10) * 10 === decade).slice(0, 4);
    el.innerHTML = `<span class="cp-label">${ICON.compare}비교할 앨범</span>
      <input id="compareSearch" list="compareOptions" placeholder="제목 · 아티스트로 찾기" autocomplete="off" aria-label="비교할 앨범 찾기">
      <datalist id="compareOptions">${[...compareOptions.keys()].map((k) => `<option value="${esc(k)}"></option>`).join("")}</datalist>
      <div class="cp-suggest">${[...sameArtist.map((it) => [it, "같은 아티스트"]), ...sameDecade.map((it) => [it, `${decade}년대`])]
        .map(([it, why]) => `<button type="button" class="cp-chip" data-compare="${esc(it.id)}" title="${esc(why)}">${esc(it.title)}<small>${esc(it.artists[0])}</small></button>`).join("")}</div>`;
  }
  el.hidden = false;
}

function setCompare(id) { state.compareWith = id; renderComparePick(); syncComposer(); $("#prompt").focus(); }
function flashComparePick() { const el = $("#comparePick"); el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash"); $("#compareSearch")?.focus(); }

function renderSuggestions() {
  const asked = chat().some((m) => m.mode === state.mode);
  const list = !asked && !state.status?.blocking ? state.detail?.suggestions?.[state.mode] ?? [] : [];
  $("#suggestions").innerHTML = list.map((s) => `<button class="chip" type="button" data-suggest="${esc(s)}">${esc(s)}</button>`).join("");
}

function summaryLine(r) {
  if (r.cached) return `저장된 답변 · 근거 ${r.cited.length}건 인용 · ${r.timing.total}초`;
  const fresh = r.collect.indexed.length;
  const head = fresh ? `새 문서 ${fresh}건 수집` : r.collected_docs ? `수집 문서 ${r.collected_docs}건 재사용` : "색인된 문서에서 검색";
  return `${head} · 근거 ${r.cited.length}건 인용 · ${r.timing.total}초`;
}

function renderMessage(m, i) {
  const mode = MODES[m.mode] ?? MODES.qa;
  if (m.role === "user") {
    return `<div class="msg msg-user" data-mode="${esc(m.mode)}"><div class="avatar">${ICON.user}</div><div>
      <div class="msg-meta">${mode.icon}${mode.label}</div><div class="bubble">${m.compare ? `<span class="vs">${ICON.compare}<b>${esc(m.compare.title)}</b> · ${esc(m.compare.artist)} 와 비교</span>` : ""}${esc(m.text)}</div></div></div>`;
  }
  let body;
  if (m.pending && m.text) {   // 답변이 생성되는 대로 (스트리밍)
    body = `<div class="answer streaming" data-index="${i}">
      <div class="md">${markdown(m.text.replace(/\[[^\]\n]*$/, ""))}</div>
      <div class="answer-foot"><span class="eq"><i></i><i></i><i></i><i></i></span>
        <span>답변 작성 중 · 근거 ${m.evidence?.length ?? 0}건 검색됨 · 근거 번호에 마우스를 올려 보세요</span></div></div>`;
  } else if (m.pending) {
    body = `<div class="pending"><div class="pending-head"><span class="eq"><i></i><i></i><i></i><i></i></span>근거를 모으는 중</div>
      <ul class="steps">${(m.steps.length ? m.steps : ["요청을 보내는 중"]).map((s) => `<li>${esc(s)}</li>`).join("")}</ul></div>`;
  } else if (m.error) {
    const last = i === chat().length - 1 && !state.busy;
    body = `<div class="error-box"><div class="error-msg">${ICON.warn}<span>${esc(m.error)}</span></div>
      ${last ? `<div class="error-actions">
        <button type="button" class="ghost-btn retry-btn" data-retry="${i}">${ICON.refresh}다시 시도</button>
        <button type="button" class="ghost-btn" data-edit="${i}" title="질문을 입력창으로 되돌려 고친 뒤 보냅니다">질문 고치기</button>
        ${m.retryable ? '<span class="muted small">잠깐의 연결 문제일 수 있습니다. 보통 다시 시도하면 됩니다.</span>' : ""}</div>` : ""}</div>`;
  } else {
    const r = m.result;
    body = `<div class="answer${state.active === i ? " active" : ""}${m.verifyAll ? " verify-all" : ""}" data-index="${i}">
      ${r.retrieval?.standalone ? `<div class="resolved"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/></svg><span>이전 대화를 이어서 <b>${esc(r.retrieval.standalone)}</b> 로 이해하고 답했습니다</span></div>` : ""}
      ${r.verdict ? `<div class="stamp ${VERDICT[r.verdict] ?? "v-unknown"}"><small>판정</small>${esc(r.verdict)}</div>` : ""}
      <div class="md">${markdown(r.answer)}</div>
      ${r.no_citation ? `<div class="no-cite">${ICON.warn}<span>이 답변에는 인용된 근거가 없습니다. 수집한 문서에서 확인된 내용이 아닐 수 있습니다.</span></div>` : ""}
      <div class="answer-foot">
        <span>${esc(summaryLine(r))}</span><span class="sep"></span>
        ${r.cited.length ? `<button type="button" class="ghost-btn" data-open="${i}" data-tab="cited">${ICON.notes}근거 ${r.cited.length}건</button>` : ""}
        ${verifyChip(m, i)}
        <button type="button" class="ghost-btn" data-open="${i}" data-tab="process">${ICON.tree}과정</button>
        ${r.cached && i === chat().length - 1 && !state.busy ? `<button type="button" class="ghost-btn" data-regen="${i}"
          title="같은 질문을 앞서 받은 답변입니다. LLM 으로 새로 생성합니다">${ICON.refresh}새로 생성</button>` : ""}
      </div>${followupChips(m, i)}</div>`;
  }
  return `<div class="msg assistant" data-mode="${esc(m.mode)}"><div class="avatar"></div><div><div class="msg-meta">${mode.icon}${mode.label}</div>${body}</div></div>`;
}

function renderThread() {
  const msgs = chat();
  $("#thread").innerHTML = msgs.map(renderMessage).join("");
  $("#clearChat").hidden = !msgs.length || state.busy;
  renderSuggestions();
}

function scrollToBottom() {
  const main = $("#main");
  main.scrollTo({ top: main.scrollHeight, behavior: "smooth" });
}

// ---------------------------------------------------------------- 수록곡 30초 미리듣기 (iTunes · 음원은 저장하지 않음)
const audio = new Audio();
audio.preload = "none";
// player: 지금 재생 중인 앨범(페이지를 옮겨도 유지 → 백그라운드 재생)
// listen: 지금 보고 있는 앨범의 덱. 둘이 같은 앨범일 때만 덱이 실시간 상태(live)를 보여준다.
const player = { itemId: null, data: null, album: null, index: -1, open: false };
const listen = { itemId: null, data: null };
const live = () => listen.itemId != null && listen.itemId === player.itemId;
const PLAY = '<svg viewBox="0 0 24 24"><path d="M8 5.5v13l10.5-6.5z"/></svg>';
const PAUSE = '<svg viewBox="0 0 24 24"><path d="M7 5h3.5v14H7zM13.5 5H17v14h-3.5z"/></svg>';
const NEXT = '<svg viewBox="0 0 24 24"><path d="M6 6.5 14 12l-8 5.5zM17.5 6v12"/></svg>';
const LIST = '<svg viewBox="0 0 24 24"><path d="M4 7h11M4 12h11M4 17h7M17 13v7M17 20l3-2"/></svg>';
const clock = (sec) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
const playingNow = () => !audio.paused && player.index >= 0;

// 볼륨: 덱의 슬라이더 · 음소거 버튼, 미니 플레이어의 음소거 버튼. 다음 접속 때도 유지한다.
const VOL_ON = '<svg viewBox="0 0 24 24"><path d="M4 9.5v5h3.5l4.5 4v-13l-4.5 4z"/><path d="M15.5 9a4 4 0 0 1 0 6M18 6.5a7.5 7.5 0 0 1 0 11"/></svg>';
const VOL_OFF = '<svg viewBox="0 0 24 24"><path d="M4 9.5v5h3.5l4.5 4v-13l-4.5 4z"/><path d="m16 9.5 5 5M21 9.5l-5 5"/></svg>';
audio.volume = Math.min(1, Math.max(0, Number(store.get("volume", 0.8)) || 0));
audio.muted = Boolean(store.get("muted", false));

function updateVolume() {
  const v = audio.muted ? 0 : audio.volume;
  const range = $("#volRange");
  if (range) { range.value = String(v); range.style.setProperty("--v", `${Math.round(v * 100)}%`); range.setAttribute("aria-valuetext", `${Math.round(v * 100)}%`); }
  for (const id of ["muteBtn", "miniMute"]) {
    const b = document.getElementById(id);
    if (b) { b.innerHTML = v === 0 ? VOL_OFF : VOL_ON; b.setAttribute("aria-label", v === 0 ? "소리 켜기" : "음소거"); }
  }
}

function toggleMute() {
  if (audio.muted || audio.volume === 0) { audio.muted = false; if (audio.volume === 0) audio.volume = 0.6; }
  else audio.muted = true;
}

audio.addEventListener("volumechange", () => { store.set("volume", audio.volume); store.set("muted", audio.muted); updateVolume(); });

// 회전은 각속도를 직접 굴린다: 켤 때 약 1초 만에 33⅓ RPM, 끌 때는 관성으로 약 3초에 걸쳐 멈춘다.
const RPM_DEG = 200; // 33⅓ RPM = 초당 200°
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const spin = { angle: 0, vel: 0, last: 0, raf: 0 };

function spinFrame(t) {
  const dt = spin.last ? Math.min(0.05, (t - spin.last) / 1000) : 0;
  spin.last = t;
  const target = live() && playingNow() && !reduceMotion.matches ? RPM_DEG : 0;
  spin.vel += (target - spin.vel) * Math.min(1, (target > spin.vel ? 3.2 : 0.9) * dt);
  if (target === 0 && spin.vel < 3) spin.vel = 0;
  spin.angle = (spin.angle + spin.vel * dt) % 360;
  document.querySelectorAll("#listen [data-spin]").forEach((el) => { el.style.transform = `rotate(${spin.angle}deg)`; });
  if (spin.vel === 0 && target === 0) { spin.raf = 0; spin.last = 0; return; }
  spin.raf = requestAnimationFrame(spinFrame);
}

function setSpin() {
  $("#albumHero .sleeve")?.classList.toggle("spinning", state.busy);   // 답변을 만드는 동안 헤더 바이닐
  $("#listen .turntable")?.classList.toggle("on", live() && playingNow()); // 재생 중이면 톤암을 내린다
  if (!spin.raf) spin.raf = requestAnimationFrame(spinFrame);
}

// 이름 → 인물 페이지 링크 (ID 가 없으면 글자만)
function personLinks(names, ids = []) {
  return names.map((n, i) => (ids[i] ? `<a class="person-link" href="#/people/${encodeURIComponent(ids[i])}">${esc(n)}</a>` : esc(n))).join(", ");
}

// ---------------------------------------------------------------- 아티스트 · 프로듀서
let peopleTimer = 0;

async function renderPeople() {
  const box = $("#peopleList");
  box.hidden = false;
  if (!box.dataset.ready) {
    box.innerHTML = `<div class="explore-head"><p class="eyebrow">Artists & producers</p><h1 class="display">아티스트</h1>
      <p class="lede">크레이트 속 앨범의 아티스트와 프로듀서입니다. 인물을 고르면 디스코그래피 타임라인 · 프로듀서 참여작 · 자주 함께한 사람을 보고, 그 인물에 대해 근거와 함께 물을 수 있습니다.</p>
      <label class="search people-search"><svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="6.5"/><path d="m16 16 4 4"/></svg>
        <input id="peopleSearch" type="search" placeholder="이름으로 찾기 (예: Kanye, 닥터 드레)" autocomplete="off" aria-label="인물 찾기"></label></div>
      <div class="people-grid" id="peopleGrid"></div>`;
    box.dataset.ready = "1";
    $("#peopleSearch").addEventListener("input", (e) => { clearTimeout(peopleTimer); peopleTimer = setTimeout(() => loadPeople(e.target.value), 200); });
  }
  loadPeople($("#peopleSearch").value);
}

async function loadPeople(q = "") {
  const rows = await api(`/api/people?limit=${q ? 120 : 60}&q=${encodeURIComponent(q.trim())}`).catch(() => []);
  $("#peopleGrid").innerHTML = rows.length ? rows.map((p) => `<a class="person-card" href="#/people/${encodeURIComponent(p.id)}">
      ${sleeve({ id: p.id, title: p.name, cover: p.cover }, "md")}
      <b>${esc(p.name)}</b><small>${p.name_ko ? `${esc(p.name_ko)} · ` : ""}앨범 ${p.albums}${p.produced ? ` · 프로듀싱 ${p.produced}` : ""}</small></a>`).join("")
    : '<p class="muted">일치하는 인물이 없습니다.</p>';
}

// ---------------------------------------------------------------- 인물 · 샘플 원곡: 앨범 화면과 같은 대화 · 라이너 노트를 쓴다
// 대화 상대(subject)만 바꾼다 — 인물은 "E:<QID>", 원곡은 "S:<원곡 키>". 근거 말풍선 · 근거 검증 · 이어서 물어보기 · 여러 번 이어 묻기가 그대로 동작한다.
const SUBJECT_MODES = ["person", "sample"];

async function openSubject(kind, id) {
  const key = kind === "person" ? `E:${id}` : `S:${id}`;
  state.subject = { kind, key, id, data: null };
  state.itemId = key;
  state.active = null;
  state.mode = kind;
  $("#landing").hidden = true;
  $("#albumView").hidden = false;
  $("#listen").hidden = true;
  $("#lineage").hidden = true;
  $("#recs").hidden = true;
  $("#albumView").classList.remove("missing");
  $("#albumHero").innerHTML = '<div class="listen-empty"><span class="eq"><i></i><i></i><i></i><i></i></span>불러오는 중</div>';
  let d;
  try {
    d = kind === "person" ? await api(`/api/people/${encodeURIComponent(id)}`) : await api(`/api/samples/original?key=${encodeURIComponent(id)}`);
  } catch (e) {   // 없는 인물 · 원곡: 이전 대상의 대화가 남지 않게 대화 영역을 숨기고 돌아갈 곳만 보인다
    if (state.subject?.key !== key) return;
    const [href, label] = kind === "person" ? ["#/people", "아티스트"] : ["#/collection", "컬렉션"];
    $("#crumbs").innerHTML = `<a class="back-btn" href="${href}"><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>${label}</a>`;
    $("#albumHero").innerHTML = `<div class="error-box">${esc(e.message)}</div>`;
    $("#albumView").classList.add("missing");
    return;
  }
  if (state.subject?.key !== key) return;
  state.subject.data = d;
  // 대화 · 안내 · 수집 문서 탭이 쓰는 공통 모양으로 맞춘다
  state.detail = kind === "person"
    ? { id: key, title: d.name, year: d.years?.[0], suggestions: { person: d.suggestions },
        collected: d.documents.map((doc) => ({ ...doc, source_type: "wikipedia", own: true, query: "" })) }
    : { id: key, title: d.title, year: d.years?.[0], suggestions: { sample: [
          `이 곡들은 “${d.title}”을 각각 어떻게 샘플링했어?`, `“${d.title}”은 원래 어떤 곡이고 왜 힙합에서 많이 쓰였어?`,
          `“${d.title}”을 크레이트에서 가장 먼저 쓴 곡은 뭐야?`] },
        collected: [] };
  const last = chat().map((m, i) => (m.result ? i : -1)).filter((i) => i >= 0).pop();
  state.active = last ?? null;
  renderSubjectHero();
  renderModes();
  renderThread();
  renderNotes();
  $("#main").scrollTop = 0;
}

function renderSubjectHero() {
  const s = state.subject;
  const d = s?.data;
  if (!d) return;
  const [c1, c2] = colorsOf(s.key);
  $("#albumView").style.setProperty("--c1", c1);
  $("#albumView").style.setProperty("--c2", c2);
  if (s.kind === "person") {
    const years = d.years ? `${d.years[0]}–${d.years[1]}` : "";
    const tl = d.as_artist.map((it) => `<a class="tl-item" href="#/album/${encodeURIComponent(it.id)}" title="${esc(it.title)}">
        <span class="tl-year">${esc(it.year ?? "")}</span>${sleeve(it, "md")}<b>${esc(it.title)}</b></a>`).join("");
    $("#crumbs").innerHTML = `<a class="back-btn" href="#/people"><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>아티스트</a>
      <span class="path">${d.as_artist.length ? "아티스트" : "프로듀서"} / <b>${esc(d.name)}</b></span>`;
    $("#albumHero").innerHTML = `<div class="subject-hero">
      <p class="eyebrow">${d.as_artist.length ? "Artist" : "Producer"}${years ? ` · ${years}` : ""}</p>
      <h1>${esc(d.name)}</h1>
      <p class="person-sub">${d.name_ko ? `${esc(d.name_ko)} · ` : ""}앨범 ${d.as_artist.length}장${d.as_producer.length ? ` · 프로듀서로 참여 ${d.as_producer.length}장` : ""}</p>
      ${d.tags.length ? `<div class="chips">${d.tags.map((t) => `<span class="chip">${esc(t.label)} <small>${t.count}</small></span>`).join("")}</div>` : ""}
      ${d.documents.length ? `<p class="person-docs">인물 문서 · ${d.documents.map((doc) => `<a href="${safeUrl(doc.url)}" target="_blank" rel="noopener">${esc(doc.title)} (${esc(LANG[doc.lang] ?? doc.lang)})</a>`).join(" · ")}</p>` : ""}
      ${d.as_artist.length ? `<details class="subject-more" open><summary>디스코그래피 <small>${d.as_artist.length}장 · 발매 순</small></summary><div class="timeline">${tl}</div></details>` : ""}
      ${d.as_producer.length ? `<details class="subject-more"><summary>프로듀서로 참여한 앨범 <small>${d.as_producer.length}장</small></summary>
        <div class="timeline">${d.as_producer.map((it) => `<a class="tl-item" href="#/album/${encodeURIComponent(it.id)}"><span class="tl-year">${esc(it.year ?? "")}</span>${sleeve(it, "md")}<b>${esc(it.title)}</b><small>${esc(it.artists.join(", "))}</small></a>`).join("")}</div></details>` : ""}
      ${d.collaborators.length ? `<details class="subject-more"><summary>자주 함께한 사람 <small>${d.collaborators.length}명</small></summary>
        <div class="chips">${d.collaborators.map((c) => `<a class="chip person-chip" href="#/people/${encodeURIComponent(c.id)}">${esc(c.name)} <small>${c.count}</small></a>`).join("")}</div></details>` : ""}
    </div>`;
  } else {
    const years = d.years ? `${d.years[0]}–${d.years[1]}` : "";
    $("#crumbs").innerHTML = `<a class="back-btn" href="#/collection"><svg viewBox="0 0 24 24"><path d="M15 6l-6 6 6 6"/></svg>컬렉션</a>
      <span class="path">샘플 원곡 / <b>${esc(d.title)}</b></span>`;
    $("#albumHero").innerHTML = `<div class="subject-hero">
      <p class="eyebrow">Sample source${years ? ` · ${years}` : ""}</p>
      <h1>${esc(d.title)}</h1>
      <p class="person-sub">${esc(d.artist)} · 크레이트 앨범 <b>${d.albums}장</b>의 곡 ${d.uses.length}개가 이 원곡을 샘플링했습니다</p>
      <details class="subject-more" open><summary>이 원곡을 쓴 곡 <small>발매 순 · 샘플 관계: MusicBrainz (CC0)</small></summary>
        <ol class="sample-uses">${d.uses.map((u) => `<li><span class="su-year">${esc(u.year ?? "?")}</span>
          <a class="su-album" href="#/album/${encodeURIComponent(u.item.id)}">${sleeve(u.item, "sm")}</a>
          <div class="su-meta"><b>${esc(u.track)}</b><small><a href="#/album/${encodeURIComponent(u.item.id)}">${esc(u.item.title)}</a> — ${esc(u.item.artists.join(", "))}</small>
            ${u.producers.length ? `<small class="su-prod">프로듀서 ${esc(u.producers.join(", "))}</small>` : ""}</div></li>`).join("")}</ol></details>
    </div>`;
  }
}

// ---------------------------------------------------------------- 왼쪽 '대화' 목록 (앨범 · 인물 · 원곡별로 저장된 대화)
function touchChat() {
  const s = state.subject;
  const it = s ? null : state.items.find((x) => x.id === state.itemId);
  state.chatMeta[state.itemId] = s
    ? { kind: s.kind, id: s.id, title: s.kind === "person" ? s.data?.name ?? s.id : s.data?.title ?? s.id,
        sub: s.kind === "person" ? "아티스트" : s.data?.artist ?? "샘플 원곡", at: Date.now() }
    : { kind: "album", id: state.itemId, title: it?.title ?? state.itemId, sub: it?.artists?.join(", ") ?? "", at: Date.now() };
}

function chatHref(id, meta) {
  if (meta?.kind === "person" || id.startsWith("E:")) return `#/people/${encodeURIComponent(id.slice(2))}`;
  if (meta?.kind === "sample" || id.startsWith("S:")) return `#/sample/${encodeURIComponent(id.slice(2))}`;
  return `#/album/${encodeURIComponent(id)}`;
}

function ago(ts) {
  if (!ts) return "";
  const m = Math.round((Date.now() - ts) / 60000);
  if (m < 1) return "방금";
  if (m < 60) return `${m}분 전`;
  if (m < 60 * 24) return `${Math.round(m / 60)}시간 전`;
  return `${Math.round(m / 1440)}일 전`;
}

function chatEntries() {
  return Object.entries(state.chats)
    .filter(([, msgs]) => msgs.some((m) => m.role === "user"))
    .map(([id, msgs]) => {
      const meta = state.chatMeta[id];
      const it = state.items.find((x) => x.id === id);
      const kind = meta?.kind ?? (id.startsWith("E:") ? "person" : id.startsWith("S:") ? "sample" : "album");
      const last = [...msgs].reverse().find((m) => m.role === "user");
      return { id, kind, meta, item: it, title: meta?.title ?? it?.title ?? id.slice(2), sub: meta?.sub ?? it?.artists?.join(", ") ?? "",
               last: last?.text ?? "", turns: msgs.filter((m) => m.role === "user").length, at: meta?.at ?? 0 };
    })
    .sort((a, b) => b.at - a.at);
}

function renderChatList() {
  const rows = chatEntries();
  $("#chatCount").textContent = rows.length ? String(rows.length) : "";
  $(".chats-note").hidden = !rows.length;
  if (state.railTab !== "chats") return;
  $("#chatList").innerHTML = rows.length ? rows.map((r) => `<li class="chat-row${r.id === state.itemId ? " current" : ""}">
      <a class="chat-item" href="${chatHref(r.id, r.meta)}"${r.id === state.itemId ? ' aria-current="true"' : ""}>
        ${r.kind === "album" && r.item ? sleeve(r.item, "sm") : `<span class="chat-ico chat-${r.kind}">${r.kind === "person" ? ICON.person : ICON.vinyl}</span>`}
        <span class="meta"><span class="t">${esc(r.title)}</span>
          <span class="q">${esc(r.last)}</span>
          <span class="a">${esc(r.sub)}${r.sub ? " · " : ""}질문 ${r.turns}개${r.at ? ` · ${ago(r.at)}` : ""}</span></span></a>
      <button type="button" class="chat-del" data-chat-del="${esc(r.id)}" aria-label="${esc(r.title)} 대화 지우기" title="대화 지우기">${ICON.close}</button></li>`).join("")
    : `<li class="list-empty">아직 대화가 없습니다. 크레이트에서 앨범을 고르거나 아티스트 · 샘플 원곡 페이지에서 물어보세요.</li>`;
}

function setRailTab(tab) {
  state.railTab = tab;
  store.set("railTab", tab);
  for (const b of document.querySelectorAll(".rail-tabs [role=tab]")) b.setAttribute("aria-selected", String(b.dataset.rail === tab));
  $("#cratePane").hidden = tab !== "crate";
  $("#chatsPane").hidden = tab !== "chats";
  renderChatList();
}

// ---------------------------------------------------------------- 이 앨범이 좋았다면 (같은 프로듀서 · 샘플 원곡 · 스타일)
const REC_ICON = { producer: ICON.person, sample: ICON.vinyl, style: ICON.check, era: ICON.check };

async function loadRecs(id) {
  const el = $("#recs");
  el.hidden = true;
  const rows = await api(`/api/items/${encodeURIComponent(id)}/recommend`).catch(() => []);
  if (state.itemId !== id || !rows.length) return;
  el.innerHTML = `<div class="recs-head"><p class="eyebrow">Side C · Next in the crate</p><h3>이 앨범이 좋았다면</h3>
      <p class="lineage-sum">같은 프로듀서 · 같은 샘플 원곡 · 같은 스타일로 골랐습니다. 이유에 마우스를 올리면 출처가 보입니다.</p></div>
    <div class="recs-grid">${rows.map((r) => `<a class="rec" href="#/album/${encodeURIComponent(r.item.id)}">
      ${sleeve(r.item, "sm")}<div class="rec-body"><b>${esc(r.item.title)}</b><small>${esc(r.item.artists.join(", "))} · ${esc(r.item.year ?? "")}</small>
      <ul>${r.reasons.map((x) => `<li class="rr-${x.kind}" title="출처: ${esc(x.source)}">${REC_ICON[x.kind] ?? ""}<span>${esc(x.text)}</span></li>`).join("")}</ul></div></a>`).join("")}</div>`;
  el.hidden = false;
}

// ---------------------------------------------------------------- 샘플 계보 (수록곡 → 원곡 → 같은 원곡을 쓴 다른 앨범)
const lineage = { itemId: null, data: null, open: store.get("lineageOpen", false) };

async function loadLineage(id) {
  lineage.itemId = id;
  lineage.data = null;
  $("#lineage").hidden = true;
  let data;
  try { data = await api(`/api/items/${encodeURIComponent(id)}/samples`); } catch { return; }
  if (lineage.itemId !== id || !data.available || !data.tracks.some((t) => t.samples.length)) return;
  lineage.data = data;
  renderLineage();
}

function renderLineage() {
  const d = lineage.data;
  const el = $("#lineage");
  if (!d) { el.hidden = true; return; }
  const st = d.stats;
  const head = `<div class="lineage-head">
      <div><p class="eyebrow">Side B · Sample lineage</p>
        <h3>샘플 계보</h3>
        <p class="lineage-sum">수록곡 ${st.tracks_total}곡 중 <b>${st.tracks_with_samples}곡</b>이 원곡 <b>${st.samples}곡</b>을 샘플링했고,
          그중 <b>${st.shared}곡</b>은 크레이트의 다른 앨범도 썼습니다.</p></div>
      <button type="button" class="ghost-btn" id="lineageToggle" aria-expanded="${lineage.open}" aria-controls="lineageBody">
        <svg viewBox="0 0 24 24"><path d="${lineage.open ? "M6 15l6-6 6 6" : "M6 9l6 6 6-6"}"/></svg>${lineage.open ? "접기" : "펼치기"}</button>
    </div>`;
  if (!lineage.open) { el.innerHTML = head; el.hidden = false; return; }
  const rows = d.tracks.filter((t) => t.samples.length).map((t) => `
    <div class="lin-row">
      <div class="lin-track" data-track="${esc(t.title)}">
        <span class="lin-no">${esc(t.number)}</span>
        <div><b>${esc(t.title)}</b>${t.producers.length ? `<small>프로듀서 ${esc(t.producers.join(", "))}</small>` : ""}
          ${t.sampled_by.length ? `<small class="lin-later">↳ 이 곡을 샘플링 · ${t.sampled_by.slice(0, 2).map((x) => esc(`${x.artist} “${x.title}”`)).join(", ")}${t.sampled_by.length > 2 ? ` 외 ${t.sampled_by.length - 2}곡` : ""}</small>` : ""}</div>
      </div>
      <div class="lin-origs">${t.samples.map((s) => `
        <div class="lin-orig" data-key="${esc(s.key)}">
          <button type="button" class="lin-ask" data-track="${esc(t.title)}" data-artist="${esc(s.artist)}" data-title="${esc(s.title)}"
            title="이 샘플에 대해 질문하기"><span class="lin-artist">${esc(s.artist)}</span><span class="lin-song">${esc(s.title)}</span></button>
          ${s.shared_total ? `<a class="lin-page" href="#/sample/${encodeURIComponent(s.key)}" title="이 원곡을 쓴 곡 모두 보기">원곡 페이지 ↗</a>` : ""}
          ${s.shared_total ? `<div class="lin-shared" aria-label="같은 원곡을 쓴 다른 앨범 ${s.shared_total}장">${s.shared.map((u) =>
            `<a href="#/album/${encodeURIComponent(u.item.id)}" title="${esc(`${u.item.title} — ${u.item.artists.join(", ")} · ${u.track}`)}">${sleeve(u.item, "sm")}</a>`).join("")}
            ${s.shared_total > s.shared.length ? `<span class="lin-more">+${s.shared_total - s.shared.length}</span>` : ""}</div>` : ""}
        </div>`).join("")}</div>
    </div>`).join("");
  el.innerHTML = `${head}
    <div class="lineage-body" id="lineageBody">
      <svg class="lin-wires" aria-hidden="true"></svg>
      <div class="lin-cols"><span>수록곡</span><span>샘플 원곡 · 같은 원곡을 쓴 크레이트 속 앨범</span></div>
      ${rows}
      <p class="lineage-foot">원곡을 누르면 그 샘플에 대해 질문할 수 있습니다 · 샘플 관계: MusicBrainz (CC0) ·
        <a href="${safeUrl(d.source_url)}" target="_blank" rel="noopener">원문 보기</a></p>
    </div>`;
  el.hidden = false;
  requestAnimationFrame(drawWires);
}

// 수록곡 → 원곡을 곡선으로 잇는다 (레이아웃이 끝난 뒤 실제 위치로 그린다)
function drawWires() {
  const body = $("#lineageBody");
  const svg = body?.querySelector(".lin-wires");
  if (!svg) return;
  const box = body.getBoundingClientRect();
  svg.setAttribute("viewBox", `0 0 ${box.width} ${box.height}`);
  svg.innerHTML = [...body.querySelectorAll(".lin-row")].map((row) => {
    const a = row.querySelector(".lin-track").getBoundingClientRect();
    return [...row.querySelectorAll(".lin-orig")].map((o) => {
      const b = o.getBoundingClientRect();
      const x1 = a.right - box.left, y1 = a.top + Math.min(a.height / 2, 22) - box.top;
      const x2 = b.left - box.left, y2 = b.top + Math.min(b.height / 2, 20) - box.top;
      const mx = (x1 + x2) / 2;
      return `<path data-key="${esc(o.dataset.key)}" d="M${x1} ${y1} C${mx} ${y1}, ${mx} ${y2}, ${x2} ${y2}"/>`;
    }).join("");
  }).join("");
}

function highlightOriginal(key) {
  const body = $("#lineageBody");
  if (!body) return;
  body.classList.toggle("focusing", Boolean(key));
  body.querySelectorAll(".lin-orig, .lin-wires path").forEach((n) => n.classList.toggle("hot", Boolean(key) && n.dataset.key === key));
}

async function loadPreviews(id) {
  // 다른 앨범을 열어도 재생 중인 곡은 멈추지 않는다 (덱만 그 앨범 것으로 바뀐다)
  listen.itemId = id;
  listen.data = null;
  $("#listen").innerHTML = '<div class="listen-empty"><span class="eq"><i></i><i></i><i></i><i></i></span>수록곡 미리듣기를 찾는 중</div>';
  let data;
  try {
    data = player.itemId === id && player.data ? player.data : await api(`/api/items/${encodeURIComponent(id)}/previews`);
  } catch (e) {
    data = { available: false, error: e.message };
  }
  if (listen.itemId !== id) return; // 그 사이 다른 앨범으로 옮겼다
  listen.data = data;
  renderListen();
}

function renderListen() {
  const d = listen.data;
  const el = $("#listen");
  if (!d) return;
  if (!d.available) {
    el.innerHTML = `<div class="listen-empty">${ICON.headphones}<span>${esc(d.error || "이 앨범은 미리듣기를 찾지 못했습니다. 스트리밍 서비스에 없거나 다른 이름으로 올라가 있을 수 있습니다.")}</span></div>`;
    return;
  }
  // 턴테이블이 있는 뼈대는 앨범마다 한 번만 그리고, 이후엔 updateDeck 으로 필요한 부분만 바꾼다
  // (통째로 다시 그리면 회전 각도 · 톤암 애니메이션이 끊긴다)
  el.innerHTML = `<div class="deck">
      ${turntable(state.detail ?? { id: listen.itemId, title: d.album.name })}
      <div class="deck-main">
        <div class="deck-head"><span class="side-label">SIDE A</span><span class="deck-album">${esc(d.album.name)} · ${esc(d.album.artist)}</span></div>
        <div id="deckTitle"></div>
        <div class="bar" id="seek" role="slider" aria-label="재생 위치" aria-valuemin="0" aria-valuemax="30"><i id="seekFill"></i></div>
        <div class="deck-controls">
          <button class="play-btn" id="playBtn"></button>
          <button class="icon-btn" id="nextBtn" aria-label="다음 곡">${NEXT}</button>
          <span class="time" id="time">0:00 / 0:30</span>
          <div class="vol"><button class="icon-btn" id="muteBtn" aria-label="음소거"></button>
            <input type="range" id="volRange" min="0" max="1" step="0.01" aria-label="볼륨"></div>
          <span class="sep"></span>
          <button class="ghost-btn" id="listBtn" aria-controls="tracks" aria-label="트랙 목록">${LIST}<span class="lbl">트랙 목록</span><b>${d.tracks.length}</b></button>
        </div>
      </div>
    </div>
    <ol class="tracks" id="tracks">${d.tracks.map((x, i) => `<li class="track" data-track="${i}" role="button" tabindex="0">
        <span class="no">${x.disc > 1 ? `${x.disc}-` : ""}${esc(x.n ?? i + 1)}</span><span class="eq"><i></i><i></i><i></i><i></i></span>
        <span class="nm">${esc(x.title)}</span><span class="dur">${x.duration_ms ? clock(x.duration_ms / 1000) : ""}</span>
        ${x.url ? `<a class="ext" href="${safeUrl(x.url)}" target="_blank" rel="noopener" aria-label="Apple Music에서 ${esc(x.title)} 열기">${ICON.ext}</a>` : "<span></span>"}
      </li>`).join("")}</ol>
    <div class="listen-foot"><span>${esc(d.attribution)} · 곡마다 30초 미리듣기 · 커버 이미지: Cover Art Archive</span>
      <a href="${safeUrl(d.album.url)}" target="_blank" rel="noopener">Apple Music에서 앨범 열기</a></div>`;
  updateDeck();
  updateVolume();
}

function updateDeck() {
  updateMini();
  const d = listen.data;
  if (!d?.available || !$("#deckTitle")) { setSpin(); return; }
  const t = live() ? d.tracks[player.index] : null;
  const on = live() && playingNow();
  $("#deckTitle").innerHTML = t
    ? `<b>${esc(t.title)}</b><span>${esc(t.n ?? player.index + 1)}번 트랙 · 30초 미리듣기</span>`
    : `<b>턴테이블에 올려 두었습니다</b><span>${d.tracks.length}곡 · 재생하면 첫 곡부터 30초씩 들려 드립니다</span>`;
  const btn = $("#playBtn");
  btn.innerHTML = on ? PAUSE : PLAY;
  btn.setAttribute("aria-label", on ? "일시정지" : "재생");
  $("#listBtn").setAttribute("aria-expanded", String(player.open));
  $("#tracks").hidden = !player.open;
  document.querySelectorAll("#tracks .track").forEach((row, i) => {
    row.setAttribute("aria-current", String(live() && i === player.index));
    row.classList.toggle("playing", live() && i === player.index && on);
  });
  setSpin();
  updateTime();
}

function updateTime() {
  const total = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : 30;
  const now = player.index >= 0 ? audio.currentTime || 0 : 0;
  const pct = `${Math.min(100, (now / total) * 100)}%`;
  const mini = $("#miniFill");
  if (mini) mini.style.width = pct;
  const fill = $("#seekFill");
  if (!fill) return;
  fill.style.width = live() ? pct : "0%";
  $("#time").textContent = live() ? `${clock(now)} / ${clock(total)}` : "0:00 / 0:30";
  $("#listen .turntable")?.style.setProperty("--p", live() ? (now / total).toFixed(3) : "0"); // 톤암이 안쪽 홈으로 이동
}

// 상단 미니 플레이어: 어느 페이지에서든 지금 재생 중인 곡을 보여주고 조작한다
function updateMini() {
  const el = $("#mini");
  const t = player.data?.tracks?.[player.index];
  if (!t) { el.hidden = true; return; }
  el.hidden = false;
  const on = playingNow();
  el.classList.toggle("playing", on);
  const a = player.album ?? { id: player.itemId, title: player.data.album.name };
  $("#miniDisc").innerHTML = sleeve(a, "sm");
  $("#miniTitle").textContent = t.title;
  $("#miniArtist").textContent = `${a.title} · ${t.artist}`;
  $("#miniPlay").innerHTML = on ? PAUSE : PLAY;
  $("#miniPlay").setAttribute("aria-label", on ? "일시정지" : "재생");
  updateVolume();
}

function playTrack(i) {
  const t = player.data?.tracks?.[i];
  if (!t) return;
  player.index = i;
  audio.src = t.preview_url;
  audio.play().catch(() => {});
  if ("mediaSession" in navigator && window.MediaMetadata) {
    navigator.mediaSession.metadata = new MediaMetadata({ title: t.title, artist: t.artist, album: player.data.album.name });
  }
  updateDeck();
}

// 덱에서 고른 곡: 보고 있는 앨범을 재생 중인 앨범으로 올린 뒤 재생
function playFromDeck(i) {
  if (!listen.data?.available) return;
  if (!live()) {
    player.itemId = listen.itemId;
    player.data = listen.data;
    player.album = state.detail ? { id: state.detail.id, title: state.detail.title, cover: state.detail.cover } : null;
  }
  playTrack(i);
}

function togglePlay() {          // 덱의 재생 버튼 · 턴테이블
  if (!live() || player.index < 0) playFromDeck(live() && player.index >= 0 ? player.index : 0);
  else if (audio.paused) audio.play().catch(() => {});
  else audio.pause();
}

function toggleMini() {
  if (audio.paused) audio.play().catch(() => {});
  else audio.pause();
}

function nextTrack() {
  if (player.data && player.index + 1 < player.data.tracks.length) playTrack(player.index + 1);
  else stopAudio();
}

function stopAudio() {
  audio.pause();
  if (audio.getAttribute("src")) { audio.removeAttribute("src"); audio.load(); }
  player.index = -1;
  setSpin();
  updateDeck();
}

for (const ev of ["play", "pause"]) audio.addEventListener(ev, updateDeck);
audio.addEventListener("ended", nextTrack);
audio.addEventListener("timeupdate", updateTime);
if ("mediaSession" in navigator) {
  navigator.mediaSession.setActionHandler("nexttrack", nextTrack);
  navigator.mediaSession.setActionHandler("play", toggleMini);
  navigator.mediaSession.setActionHandler("pause", () => audio.pause());
}

// ---------------------------------------------------------------- 질문 보내기
async function ask(question, { fresh = false } = {}) {
  // 인물 · 원곡 대화는 그 대상의 모드로만 보낸다 (앨범 모드로 보내면 서버가 "앨범을 찾을 수 없습니다"로 거절)
  if (state.subject && state.mode !== state.subject.kind) { state.mode = state.subject.kind; renderModes(); }
  const compare = state.mode === "compare";
  if (compare && !state.compareWith) { flashComparePick(); return; }
  const text = question.trim() || (compare ? "두 앨범을 비교해 줘." : "");
  if (!text || state.busy || !state.itemId || state.status?.blocking) return;
  state.busy = true;
  syncComposer();
  const msgs = chat();
  const mode = state.mode;
  const history = recentHistory(msgs);   // 새 질문을 넣기 전의 대화 (지시어 풀이용)
  const other = compare ? state.items.find((it) => it.id === state.compareWith) : null;
  msgs.push({ role: "user", mode, text, ...(other ? { compare: { id: other.id, title: other.title, artist: other.artists[0] } } : {}) });
  touchChat();
  const pending = { role: "assistant", mode, pending: true, steps: [], text: "", evidence: null };
  msgs.push(pending);
  const index = msgs.length - 1;
  renderThread();
  renderHero(true);
  scrollToBottom();
  // 스트리밍 표시: 게이트웨이는 토큰을 몇 개씩 묶어 보내므로 받은 대로 그리면 '멈칫-덩어리-멈칫'으로 보인다.
  // 받은 글은 received 에 쌓고, 화면(pending.text)은 매 프레임 밀린 양에 비례해 조금씩 풀어서 일정한 속도로 흐르게 한다.
  // 모델이 빨라서 수백 자가 0.3~5초 안에 몰려 오므로, 밀린 글을 약 1초에 걸쳐(최소 초당 40자) 시간 기준으로 푼다.
  let received = "";
  let raf = 0;
  let last = 0;
  let carry = 0;
  const follow = () => { const m = $("#main"); return m.scrollHeight - m.scrollTop - m.clientHeight < 160; };
  const paintSteps = () => { const node = $("#thread").children[index]; if (node) node.outerHTML = renderMessage(pending, index); };
  const frame = (now) => {
    raf = 0;
    const backlog = received.length - pending.text.length;
    if (backlog <= 0) { last = 0; return; }
    const dt = last ? Math.min(0.1, (now - last) / 1000) : 1 / 60;
    last = now;
    carry += Math.min(500 * dt, Math.max(40 * dt, (backlog * dt) / 0.9));   // 초당 40~500자. 소수점 몫은 다음 프레임으로
    const step = Math.floor(carry);
    if (step < 1) { raf = requestAnimationFrame(frame); return; }
    carry -= step;
    const stick = follow();
    const firstPaint = !pending.text;
    pending.text = received.slice(0, pending.text.length + step);
    const node = $("#thread").children[index];
    const md = node?.querySelector(".answer.streaming .md");
    const visible = pending.text.replace(/\[[^\]\n]*$/, ""); // 덜 도착한 [근거 … 표기는 닫힐 때까지 숨긴다
    if (firstPaint || !md) node.outerHTML = renderMessage(pending, index);   // 처음 한 번만 통째로
    else md.innerHTML = markdown(visible);                                    // 이후엔 본문만 바꿔 그린다
    if (stick) $("#main").scrollTop = $("#main").scrollHeight;
    raf = requestAnimationFrame(frame);
  };
  const drain = () => new Promise((resolve) => {   // 끝까지 다 풀어 보여준 뒤 최종 답변으로 바꾼다 (최대 6초)
    const t0 = performance.now();
    if (!raf && received.length > pending.text.length) raf = requestAnimationFrame(frame);
    const wait = () => (pending.text.length >= received.length || performance.now() - t0 > 6000 ? resolve() : requestAnimationFrame(wait));
    wait();
  });
  try {
    const send = () => streamPost("/api/ask/stream", {
      item_id: state.itemId, question: text, mode, history, compare_with: other?.id ?? null, fresh,
      top_k: state.prefs.top_k || null, search_type: state.prefs.search_type || null,
    }, {
      progress: (step) => { pending.steps.push(step); if (!pending.text) paintSteps(); },
      evidence: (ev) => { pending.evidence = ev; },
      token: (t) => { received += t; if (!raf) raf = requestAnimationFrame(frame); },
    });
    let result;
    try {
      result = await send();
    } catch (e) {
      // 잠깐의 연결 문제이고 아직 답변 글자가 오지 않았으면 한 번만 조용히 다시 보낸다 (글자가 온 뒤면 중복되므로 버튼으로)
      if (!isRetryable(e) || received) throw e;
      pending.steps.push("연결이 불안정해 다시 시도하는 중");
      paintSteps();
      await new Promise((r) => setTimeout(r, 1500));
      result = await send();
    }
    await drain();
    if (raf) cancelAnimationFrame(raf);
    msgs[index] = { role: "assistant", mode, result };
    loadFollowups(msgs, index, text);
    loadVerify(msgs, index);
    state.active = index;
    state.notesTab = result.cited.length ? "cited" : "process";
  } catch (e) {
    msgs[index] = { role: "assistant", mode, error: friendlyError(e), retryable: isRetryable(e) };
  } finally {
    state.busy = false;
    saveChats();
    renderHero(false);
    renderThread();
    renderNotes();
    syncComposer();
    scrollToBottom();
    if (!state.subject) api(`/api/items/${encodeURIComponent(state.itemId)}`).then((d) => { state.detail = d; if (state.active == null) renderNotes(); }).catch(() => {});
    loadStatus();
  }
}

// ---------------------------------------------------------------- 이어서 물어보기 (답변 아래 질문 칩)
async function loadFollowups(msgs, index, asked) {
  const m = msgs[index];
  const r = m.result;
  try {
    const data = await api("/api/followups", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        item_id: r.item_id, question: r.retrieval?.standalone || asked, answer: r.answer,
        evidence_titles: r.cited.map((e) => (e.section ? `${e.title} > ${e.section}` : e.title)).slice(0, 12),
      }),
    });
    m.followups = data.followups || [];
  } catch { m.followups = []; }
  saveChats();
  if (chat() === msgs) {   // 그 사이 다른 앨범으로 옮기지 않았으면 그 답변만 다시 그린다
    const node = $("#thread").children[index];
    if (node) node.outerHTML = renderMessage(m, index);
  }
}

// ---------------------------------------------------------------- 근거 검증 (답변 문장 ↔ 인용 근거)
const VERIFY_LABEL = { supported: "지지", partial: "부분", unsupported: "근거 약함" };

async function loadVerify(msgs, index) {
  const m = msgs[index];
  const r = m.result;
  if (!r.cited.length) return;
  m.verify = { pending: true };
  try {
    m.verify = await api("/api/verify", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ answer: r.answer, evidence: r.cited.map((e) => ({ n: e.n, title: e.section ? `${e.title} > ${e.section}` : e.title, content: e.content.slice(0, 5000) })) }),
    });
  } catch { m.verify = null; }
  saveChats();
  if (chat() === msgs) {
    const node = $("#thread").children[index];
    if (node) node.outerHTML = renderMessage(m, index);
    if (state.active === index) renderNotes();
  }
}

function verifyChip(m, i) {
  if (!m.verify) return "";
  if (m.verify.pending) return '<span class="verify-chip pending"><span class="eq"><i></i><i></i><i></i></span>근거 검증 중</span>';
  const s = m.verify.summary || {};
  if (!m.verify.claims?.length) return "";
  const weak = (s.unsupported || 0) > 0 ? "weak" : (s.partial || 0) > 0 ? "mixed" : "ok";
  return `<button type="button" class="ghost-btn verify-chip ${weak}" data-vtoggle="${i}" aria-pressed="${!!m.verifyAll}"
    title="${m.verifyAll ? "누르면 답변의 판정 표시를 문제 문장만 남깁니다" : "누르면 답변의 모든 문장에 판정(지지 · 부분 · 근거 약함)을 표시하고 문장별 이유를 엽니다"}">
    ${ICON.check}검증 · 지지 ${s.supported || 0}${s.partial ? ` · 부분 ${s.partial}` : ""}${s.unsupported ? ` · 약함 ${s.unsupported}` : ""}</button>`;
}

function verifyView(v) {
  if (!v?.claims?.length) return '<div class="notes-empty">검증할 문장이 없습니다.</div>';
  const s = v.summary;
  return `<div class="verify">
    <p class="muted small">답변에서 근거 번호가 붙은 문장 ${v.claims.length}개를, 그 문장이 인용한 근거 원문과 하나씩 대조했습니다.
      <b class="v-supported">지지 ${s.supported}</b> · <b class="v-partial">부분 ${s.partial}</b> · <b class="v-unsupported">근거 약함 ${s.unsupported}</b></p>
    <p class="muted small verify-legend">답변에서 <span class="lg lg-partial">점선 밑줄</span>은 부분, <span class="lg lg-unsupported">물결 밑줄</span>은 근거 약함인 문장입니다.
      카드에 마우스를 올리면 답변의 그 문장이 강조되고, 누르면 그 문장으로 이동합니다.</p>
    ${v.claims.map((c, k) => `<div class="claim v-${c.verdict}" data-claim="${k}" tabindex="0">
      <div class="claim-head"><span class="claim-tag">${VERDICT_ICON[c.verdict]}${VERIFY_LABEL[c.verdict]}</span>
        ${c.cited.map((n) => `<button type="button" class="cite" data-n="${n}">근거 ${n}</button>`).join("")}</div>
      <p class="claim-text">${esc(c.text.replace(/\*\*|`/g, ""))}</p><p class="claim-why">${esc(c.reason)}</p></div>`).join("")}
  </div>`;
}
// 답변 본문에서 검증한 문장을 찾아 감싼다: 부분 · 근거 약함은 늘 밑줄, 지지는 배지를 눌러 '전체 표시'일 때만 보인다.
// 판정 문장은 원문(마크다운)에서 근거 표기를 뺀 글이므로, 화면 글자에서 공백 · 마크다운 기호를 빼고 맞춘다.
const squeeze = (t) => t.replace(/\[([^\]]+)\]\([^)]+\)/g, "$1").replace(/^\s*\d+[.)]\s+/, "").replace(/[*`|#]/g, "").replace(/\s+/g, "");

function textChars(md) {
  const chars = [];
  const walk = document.createTreeWalker(md, NodeFilter.SHOW_TEXT, {
    acceptNode: (n) => (n.parentElement.closest(".cite") ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT),
  });
  for (let n = walk.nextNode(); n; n = walk.nextNode()) {
    for (let o = 0; o < n.data.length; o += 1) if (!/\s/.test(n.data[o])) chars.push({ node: n, o, ch: n.data[o] });
  }
  return chars;
}

function markClaims(answerEl, m) {
  const md = answerEl.querySelector(".md");
  const claims = m?.verify?.claims;
  if (!md || !claims?.length || answerEl.dataset.vmarked) return;
  answerEl.dataset.vmarked = "1";
  let from = 0;
  claims.forEach((c, k) => {
    const want = squeeze(c.text);
    if (want.length < 4) return;
    const chars = textChars(md);
    const flat = chars.map((x) => x.ch).join("");
    let at = flat.indexOf(want, from);
    if (at < 0) at = flat.indexOf(want);
    let len = want.length;
    if (at < 0) {   // 글자가 조금 다르면 앞부분으로 위치를 찾고 길이만큼 표시
      const head = want.slice(0, Math.min(24, want.length));
      at = flat.indexOf(head, from);
      if (at < 0) at = flat.indexOf(head);
      len = Math.min(want.length, flat.length - at);
    }
    if (at < 0) return;
    from = at + len;
    const span = chars.slice(at, at + len);
    if (span.some((x) => x.node.parentElement.closest(".vc"))) return;   // 다른 문장과 겹치면 건너뛴다
    const byNode = new Map();
    for (const x of span) {
      const r = byNode.get(x.node) ?? { a: x.o, b: x.o };
      r.b = x.o;
      byNode.set(x.node, r);
    }
    for (const [node, { a, b }] of byNode) {
      const tail = node.splitText(b + 1);
      const mid = node.splitText(a);
      const w = document.createElement("span");
      w.className = `vc vc-${c.verdict}`;
      w.dataset.claim = String(k);
      mid.parentNode.insertBefore(w, tail);
      w.appendChild(mid);
    }
  });
}

function markAllClaims() {
  const msgs = chat();
  document.querySelectorAll("#thread .answer[data-index]:not(.streaming)").forEach((el) => markClaims(el, msgs[Number(el.dataset.index)]));
}

// 지지 문장은 '전체 표시'일 때만 반응한다
const claimMarkActive = (mark) => !mark.classList.contains("vc-supported") || mark.closest(".answer")?.classList.contains("verify-all");

function setClaimFocus(index, k, on) {
  document.querySelectorAll(`#thread .answer[data-index="${index}"] .vc[data-claim="${k}"]`).forEach((x) => x.classList.toggle("vc-focus", on));
}

function showClaimTip(mark) {
  const i = Number(mark.closest(".answer")?.dataset.index);
  const c = chat()[i]?.verify?.claims?.[Number(mark.dataset.claim)];
  if (!c) return;
  const tip = $("#citeTip");
  tip.innerHTML = `<div class="ev-head"><span class="claim-tag tip-${c.verdict}">${VERDICT_ICON[c.verdict]}${VERIFY_LABEL[c.verdict]}</span>
      ${c.cited.map((n) => `<span class="ev-n">근거 ${n}</span>`).join("")}</div>
    <p>${esc(c.reason)}</p><div class="tip-foot">누르면 라이너 노트의 검증 결과로 이동합니다</div>`;
  tip.hidden = false;
  const r = [...mark.closest(".answer").querySelectorAll(`.vc[data-claim="${mark.dataset.claim}"]`)].pop().getBoundingClientRect();
  const w = tip.offsetWidth, h = tip.offsetHeight;
  const left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, window.innerWidth - w - 8));
  const above = mark.getBoundingClientRect().top - h - 10;
  tip.style.left = `${left}px`;
  tip.style.top = `${above > 70 ? above : r.bottom + 10}px`;
  tip.classList.toggle("below", above <= 70);
}

function focusClaimCard(mark) {
  const i = Number(mark.closest(".answer").dataset.index);
  const k = mark.dataset.claim;
  hideTip();
  state.active = i;
  state.notesTab = "verify";
  renderNotes();
  openNotes();
  const card = $(`#notesBody .claim[data-claim="${k}"]`);
  if (card) { card.scrollIntoView({ block: "center", behavior: "smooth" }); card.classList.remove("flash"); void card.offsetWidth; card.classList.add("flash"); }
}

function focusClaimSentence(k) {
  const marks = [...document.querySelectorAll(`#thread .answer[data-index="${state.active}"] .vc[data-claim="${k}"]`)];
  if (!marks.length) return;
  if (narrow(1280)) closeDrawers();
  marks[0].scrollIntoView({ block: "center", behavior: "smooth" });
  marks.forEach((x) => { x.classList.remove("vc-flash"); void x.offsetWidth; x.classList.add("vc-flash"); });
}

const VERDICT_ICON = {
  supported: '<svg viewBox="0 0 24 24"><path d="m5 12 4.5 4.5L19 7"/></svg>',
  partial: '<svg viewBox="0 0 24 24"><path d="M6 12h12"/></svg>',
  unsupported: '<svg viewBox="0 0 24 24"><path d="M12 7v6M12 17h.01"/></svg>',
};

function followupChips(m, i) {
  const msgs = chat();
  if (!m.followups?.length || i !== msgs.length - 1 || state.busy) return "";   // 가장 최근 답변에만
  return `<div class="followups" aria-label="이어서 물어보기">
    <span class="followups-label"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 0 11H11"/></svg>이어서 물어보기</span>
    ${m.followups.map((q) => `<button type="button" class="fchip" data-followup="${esc(q)}">${esc(q)}</button>`).join("")}
  </div>`;
}

function hasAnswer() { return state.itemId != null && chat().some((m) => m.result?.answer); }

// 이 앨범의 최근 대화(최대 3왕복). 서버는 "그 사람", "그 곡" 같은 지시어를 푸는 데만 쓴다.
function recentHistory(msgs, maxMessages = 6) {
  const turns = [];
  for (const m of msgs) {
    if (m.role === "user") turns.push({ role: "user", text: m.text });
    else if (m.result?.answer) turns.push({ role: "assistant", text: m.result.answer.slice(0, 1500) });
  }
  return turns.slice(-maxMessages);
}

function syncComposer() {
  const blocked = Boolean(state.status?.blocking);
  const ta = $("#prompt");
  ta.disabled = blocked || state.busy;
  $("#composer .send").disabled = blocked || state.busy;
  $("#composer").classList.toggle("busy", state.busy);
  if (blocked) ta.placeholder = "설정이 끝나면 질문할 수 있습니다";
  else if (state.detail) ta.placeholder = hasAnswer() && state.mode === "qa" ? "이어서 물어보세요 — 예: 그 프로듀서가 만든 다른 곡은?" : MODES[state.mode].ph(state.detail.title);
  $(".composer-hint").textContent = hasAnswer()
    ? "앞 대화를 이어서 물을 수 있습니다(그 사람 · 그 곡 …) · Enter 보내기 · 모든 답에는 출처가 붙습니다"
    : "Enter 보내기 · Shift+Enter 줄바꿈 · 모든 답에는 출처가 붙습니다";
}

// ---------------------------------------------------------------- 라이너 노트 (근거 패널)
function evidenceCard(e, citedSet) {
  const where = [e.section && esc(e.section), e.lang && (LANG[e.lang] ?? esc(e.lang)), e.url && `<a href="${safeUrl(e.url)}" target="_blank" rel="noopener">원문 보기</a>`].filter(Boolean);
  const body = e.content.replace(/^\[[^\]]*\]\n/, "").trim();
  return `<article class="ev${citedSet && !citedSet.has(e.n) ? " dim" : ""}" id="ev-${e.n}">
    <div class="ev-head"><span class="ev-n">근거 ${e.n}</span><span class="src src-${esc(e.source_type)}">${esc(e.source_label || SOURCE[e.source_type])}</span></div>
    <h4>${esc(e.title)}</h4>
    <div class="where">${where.join("<span>·</span>")}</div>
    <p class="body">${esc(body)}</p>
    ${body.length > 320 ? '<button type="button" class="more">더 보기</button>' : ""}
  </article>`;
}

function processView(r) {
  const c = r.collect;
  const skipped = new Set(c.skipped_queries.map((q) => `${q.lang}:${q.query}`));
  const docRow = (d, extra = "") => `<div class="doc-row"><span class="src src-${esc(d.source_type || "wikipedia")}">${esc(SOURCE[d.source_type] ?? "위키백과")}</span>
    <div class="grow"><a href="${safeUrl(d.url)}" target="_blank" rel="noopener">${esc(d.title)}</a><span class="sm">${extra}</span></div></div>`;
  return `<div class="process">
    ${r.retrieval.standalone ? `<h5>이전 대화를 반영한 질문</h5><p class="standalone">${esc(r.retrieval.standalone)}</p>` : ""}
    <h5>검색어 (프롬프트 1)</h5>
    ${c.queries.length ? c.queries.map((q) => `<span class="qchip${skipped.has(`${q.lang}:${q.query}`) ? " qchip-skip" : ""}">${esc(q.query)}<small>${esc(q.lang)}</small></span>`).join("") : '<p class="muted small">추가 검색어 없이 앨범 문서만 사용했습니다.</p>'}
    ${(c.keywords || []).length ? `<p class="muted small">문서에서 그대로 찾은 이름 · 용어: ${c.keywords.map((k) => `<code>${esc(k)}</code>`).join(" ")}</p>` : ""}
    ${c.skipped_queries.length ? `<p class="muted small">줄 그은 검색어 ${c.skipped_queries.length}개는 이미 수집해 다시 수집하지 않았습니다.</p>` : ""}
    <h5>새로 색인한 문서</h5>
    ${c.indexed.length ? c.indexed.map((d) => docRow(d, `청크 ${d.chunks}개${d.own ? ' · <span class="tag-own">앨범 문서</span>' : ""}`)).join("") : '<p class="muted small">없음 — 이미 수집한 문서를 재사용했습니다.</p>'}
    ${c.candidates.length ? `<h5>후보 선별 (프롬프트 2)</h5><p class="muted small">후보 ${c.candidates.length}건 중 ${c.selected.length}건 선별 · ${c.discarded.length}건 제외</p>
      ${c.discarded.slice(0, 8).map((d) => docRow({ ...d, source_type: "wikipedia" }, esc(d.reason))).join("")}` : ""}
    ${(c.notes || []).map((n) => `<p class="muted small">${esc(n)}</p>`).join("")}
    <h5>검색 설정</h5>
    <dl class="kv"><dt>검색 방식</dt><dd>${r.retrieval.search_type === "mmr" ? "MMR" : "유사도"}</dd>
      <dt>Top-k</dt><dd>메타 1 + 문서 ${esc(r.retrieval.top_k)}</dd>
      <dt>검색된 근거</dt><dd>${r.evidence.length}건 중 ${r.cited.length}건 인용</dd>
      <dt>시간</dt><dd>수집 ${r.timing.collect}초 / 전체 ${r.timing.total}초</dd></dl>
  </div>`;
}

function collectedView() {
  const docs = state.detail?.collected ?? [];
  if (!docs.length) return `<div class="notes-empty">${DISC}<p>아직 수집한 문서가 없습니다.<br>첫 질문을 하면 앨범 문서부터 모읍니다.</p></div>`;
  return `<div class="process">${docs.map((d) => `<div class="doc-row"><span class="src src-${esc(d.source_type)}">${esc(SOURCE[d.source_type] ?? d.source_type)}</span>
    <div class="grow"><a href="${safeUrl(d.url)}" target="_blank" rel="noopener">${esc(d.title)}</a>
    <span class="sm">${d.lang ? `${LANG[d.lang] ?? esc(d.lang)} · ` : ""}청크 ${d.chunks}개 · ${d.own ? '<span class="tag-own">앨범 문서</span>' : `검색어: ${esc(d.query)}`}</span></div></div>`).join("")}</div>`;
}

function renderNotes() {
  const msg = state.active != null ? chat()[state.active] : null;
  const r = msg?.result;
  const tabs = r
    ? [["cited", "인용 근거", r.cited.length], ...(msg.verify?.claims?.length ? [["verify", "검증", msg.verify.claims.length]] : []),
      ["all", "검색된 근거", r.evidence.length], ["process", "과정", null], ["docs", "수집 문서", state.detail?.collected?.length ?? 0]]
    : [["docs", "수집 문서", state.detail?.collected?.length ?? 0]];
  if (!tabs.some(([k]) => k === state.notesTab)) state.notesTab = tabs[0][0];
  $("#notesTabs").innerHTML = tabs.map(([k, label, n]) =>
    `<button role="tab" data-tab="${k}" aria-selected="${k === state.notesTab}">${label}${n != null ? `<b>${n}</b>` : ""}</button>`).join("");
  let html = "";
  if (state.notesTab === "cited") html = r.cited.length ? r.cited.map((e) => evidenceCard(e)).join("") : `<div class="notes-empty">인용된 근거가 없습니다.</div>`;
  else if (state.notesTab === "all") { const cited = new Set(r.cited.map((e) => e.n)); html = r.evidence.map((e) => evidenceCard(e, cited)).join(""); }
  else if (state.notesTab === "process") html = processView(r);
  else if (state.notesTab === "verify") html = verifyView(msg.verify);
  else html = collectedView();
  $("#notesBody").innerHTML = html;
  document.querySelectorAll(".answer").forEach((el) => el.classList.toggle("active", Number(el.dataset.index) === state.active));
}

// ---------------------------------------------------------------- 근거 호버 팝오버
function evidenceOf(index, n) {
  const m = chat()[index];
  return (m?.result?.evidence ?? m?.evidence ?? []).find((e) => e.n === n);
}

function showTip(chip) {
  const idx = Number(chip.closest(".answer")?.dataset.index);
  const e = Number.isNaN(idx) ? null : evidenceOf(idx, Number(chip.dataset.n));
  const tip = $("#citeTip");
  if (!e) { tip.hidden = true; return; }
  const body = e.content.replace(/^\[[^\]]*\]\n/, "").replace(/\s+/g, " ").trim();
  const where = [e.section, e.lang && (LANG[e.lang] ?? e.lang)].filter(Boolean).map(esc).join(" · ");
  tip.innerHTML = `<div class="ev-head"><span class="ev-n">근거 ${e.n}</span><span class="src src-${esc(e.source_type)}">${esc(e.source_label || SOURCE[e.source_type])}</span></div>
    <b>${esc(e.title)}</b>${where ? `<div class="tip-where">${where}</div>` : ""}
    <p>${esc(body.slice(0, 280))}${body.length > 280 ? "…" : ""}</p>
    <div class="tip-foot">${chat()[idx]?.result ? "누르면 라이너 노트에서 전체를 봅니다" : "답변이 끝나면 라이너 노트에서 전체를 볼 수 있습니다"}</div>`;
  tip.hidden = false;
  chip.setAttribute("aria-describedby", "citeTip");
  const r = chip.getBoundingClientRect();
  const w = tip.offsetWidth, h = tip.offsetHeight;
  const left = Math.max(8, Math.min(r.left + r.width / 2 - w / 2, window.innerWidth - w - 8));
  const above = r.top - h - 10;
  tip.style.left = `${left}px`;
  tip.style.top = `${above > 70 ? above : r.bottom + 10}px`;
  tip.classList.toggle("below", above <= 70);
}

function hideTip() {
  $("#citeTip").hidden = true;
  document.querySelectorAll('.cite[aria-describedby="citeTip"]').forEach((c) => c.removeAttribute("aria-describedby"));
}

function focusEvidence(index, n) {
  if (!chat()[index]?.result) return; // 스트리밍 중에는 팝오버로만
  state.active = index;
  const r = chat()[index]?.result;
  state.notesTab = r?.cited.some((e) => e.n === n) ? "cited" : "all";
  renderNotes();
  openNotes();
  const card = document.getElementById(`ev-${n}`);
  if (card) {
    card.scrollIntoView({ behavior: "smooth", block: "nearest" });
    card.classList.add("flash");
    setTimeout(() => card.classList.remove("flash"), 1400);
  }
}

// 좁은 화면에서 서랍으로 여닫기
const narrow = (px) => window.matchMedia(`(max-width: ${px}px)`).matches;
function openNotes() { if (narrow(1280)) { document.body.classList.add("notes-open"); $("#scrim").hidden = false; } }
function closeDrawers() { document.body.classList.remove("notes-open", "rail-open"); $("#scrim").hidden = true; $("#railToggle").setAttribute("aria-expanded", "false"); }

// ---------------------------------------------------------------- 디깅 (F2011)
function renderDigExamples() {
  $("#digExamples").innerHTML = DIG_EXAMPLES.map((x) => `<button type="button" class="chip" data-dig="${esc(x)}">${esc(x)}</button>`).join("");
}

async function dig(condition) {
  const text = condition.trim();
  if (!text || state.busy) return;
  if (state.status?.blocking) { $("#digStatus").innerHTML = `<span class="error-box">${esc(state.status.blocking.message)}</span>`; return; }
  state.busy = true;
  $("#digInput").value = text;
  $("#digForm button").disabled = true;
  const status = $("#digStatus");
  status.innerHTML = '<span class="eq"><i></i><i></i><i></i><i></i></span><span>디깅 중</span>';
  try {
    const r = await streamPost("/api/explore/stream", { condition: text }, (step) => { status.lastElementChild.textContent = step; });
    status.innerHTML = `${ICON.check}<span>후보 ${r.candidates}건 중 ${r.picks.length}건 선별 · ${r.elapsed}초</span>`;
    $("#digResults").innerHTML = `<h2 class="dig-title">‘${esc(r.condition)}’</h2>
      <p class="dig-sub">후보 ${r.candidates}건(메타데이터 필터 ${r.filter_hits ?? 0}건 + 유사도 검색) 중 조건을 모두 만족한 앨범만 골랐습니다.</p>
      ${r.picks.length ? `<div class="grid">${r.picks.map((p) => albumCard(p.item, p.reason)).join("")}</div>`
        : '<div class="notes-empty">조건을 모두 만족하는 앨범을 찾지 못했습니다. 조건을 조금 넓혀 보세요.</div>'}`;
  } catch (e) {
    status.innerHTML = `<span class="error-box">${esc(e.message)}</span>`;
  } finally {
    state.busy = false;
    $("#digForm button").disabled = false;
  }
}

// ---------------------------------------------------------------- 컬렉션 현황
const nf = (n) => Number(n ?? 0).toLocaleString();
const JOB_STATUS = { running: ["진행 중", "running"], done: ["완료", "done"], failed: ["실패", "failed"], stalled: ["멈춤", "failed"] };
const COUNT_LABEL = { docs: "문서", chunks: "청크", albums: "앨범", tracks: "곡" };

function duration(sec) {
  if (sec == null) return "-";
  if (sec < 60) return `${Math.round(sec)}초`;
  const m = Math.round(sec / 60);
  return m < 60 ? `약 ${m}분` : `약 ${Math.floor(m / 60)}시간 ${m % 60}분`;
}

function hbars(rows, { value, label, note }) {   // 단일 계열 가로 막대 (값은 막대 끝에)
  const max = Math.max(1, ...rows.map(value));
  return `<div class="hbars">${rows.map((r) => `<div class="hbar" title="${esc(label(r))}: ${nf(value(r))}">
      <span class="hb-label">${esc(label(r))}</span>
      <span class="hb-track"><i style="width:${((value(r) / max) * 100).toFixed(1)}%"></i></span>
      <span class="hb-val">${nf(value(r))}${note ? `<small>${esc(note(r))}</small>` : ""}</span></div>`).join("")}</div>`;
}

function columns(rows) {   // 단일 계열 세로 막대 (연대별)
  const max = Math.max(1, ...rows.map((r) => r.value));
  return `<div class="cols">${rows.map((r) => `<div class="col" title="${esc(r.label)}: ${nf(r.value)}장">
      <span class="col-val">${nf(r.value)}</span><span class="col-bar" style="height:${((r.value / max) * 100).toFixed(1)}%"></span>
      <span class="col-label">${esc(r.label)}</span></div>`).join("")}</div>`;
}

function jobCard(j) {
  const [label, cls] = JOB_STATUS[j.status] ?? [j.status, ""];
  const pct = j.total ? Math.min(100, (j.done / j.total) * 100) : 0;
  const counts = Object.entries(j.counts || {}).map(([k, v]) => `<span class="chip">${COUNT_LABEL[k] ?? esc(k)} +${nf(v)}</span>`).join("");
  return `<div class="job job-${cls}">
    <div class="job-head"><b>${esc(j.label)}</b><span class="job-status">${label}</span></div>
    <div class="job-bar"><i style="width:${pct.toFixed(1)}%"></i></div>
    <div class="job-meta"><span><b>${nf(j.done)}</b> / ${nf(j.total)} (${pct.toFixed(0)}%)</span>
      ${j.status === "running" ? `<span>남은 시간 ${duration(j.eta_sec)}</span><span>분당 ${j.rate_per_min ?? "-"}건</span>` : ""}
      ${j.errors ? `<span class="job-err">오류 ${nf(j.errors)}</span>` : ""}
      ${j.current ? `<span class="job-cur">${j.status === "running" ? "지금" : "마지막"}: ${esc(j.current)}</span>` : ""}</div>
    ${counts ? `<div class="chips">${counts}</div>` : ""}</div>`;
}

async function renderCollection() {
  let d, top;
  try { [d, top] = await Promise.all([api("/api/collection"), api("/api/samples/top?limit=12").catch(() => null)]); } catch (e) {
    $("#collectionBody").innerHTML = `<div class="error-box">${esc(e.message)}</div>`;
    return;
  }
  if (state.view !== "collection") return;
  const T = d.totals;
  const tile = (label, value, sub) => `<div class="stat"><span class="stat-label">${label}</span><b class="stat-value">${value}</b><span class="stat-sub">${sub}</span></div>`;
  const s = d.settings;
  $("#collectionBody").innerHTML = `
    <div class="stats">
      ${tile("앨범", nf(T.albums), `메타데이터 색인 ${nf(T.meta_indexed)}건`)}
      ${tile("근거 문서", nf(T.documents), `청크 ${nf(T.doc_chunks)}개`)}
      ${tile("앨범 자체 문서 수집 완료", `${nf(T.albums_full_docs)}<small>/${nf(T.albums)}</small>`, `진행 중 ${nf(T.albums_partial_docs)}장 · 위키 한/영 + MusicBrainz 중 있는 것`)}
      ${tile("아티스트 · 프로듀서 문서", nf(T.entities), "앨범 질문 때 함께 검색")}
      ${tile("미리듣기", `${nf(T.previews_available)}<small>/${nf(T.previews_checked)}</small>`, `확인한 앨범 중 · ${nf(T.preview_tracks)}곡 · 나머지는 열 때 확인`)}
      ${tile("실제 커버", `${nf(T.covers_available)}<small>/${nf(T.albums)}</small>`, "Cover Art Archive")}
    </div>
    <section class="panel"><div class="panel-head"><h2>수집 작업</h2><span class="muted small">5초마다 새로 고칩니다</span></div>
      ${d.jobs.length ? `<div class="jobs">${d.jobs.map(jobCard).join("")}</div>`
        : '<p class="muted small">기록된 수집 작업이 없습니다. <code>python -m crate.collect.bulk_ingest</code> 를 실행하면 여기서 진행 상황을 볼 수 있습니다.</p>'}</section>
    <div class="panel-grid">
      <section class="panel"><div class="panel-head"><h2>출처별 근거 구성</h2><span class="muted small">청크 수 · 문서 수</span></div>
        ${hbars(d.sources, { value: (r) => r.chunks, label: (r) => r.source, note: (r) => ` · 문서 ${nf(r.documents)}` })}</section>
      <section class="panel"><div class="panel-head"><h2>연대별 앨범</h2></div>${columns(d.decades)}</section>
    </div>
    <section class="panel"><div class="panel-head"><h2>장르 상위 10개</h2><span class="muted small">앨범 한 장에 장르가 여러 개 달릴 수 있습니다</span></div>
      ${hbars(d.genres, { value: (r) => r.value, label: (r) => r.label })}</section>
    ${top?.originals.length ? `<section class="panel"><div class="panel-head"><h2>가장 많이 샘플링된 원곡</h2>
        <span class="muted small">크레이트 속 앨범 수 기준 · 수록곡 문서를 받은 ${nf(top.albums_indexed)}장 중 ${nf(top.albums_with_samples)}장에 샘플 관계 · MusicBrainz</span></div>
      <ol class="top-samples">${top.originals.map((o, i) => `<li>
        <span class="ts-rank">${i + 1}</span>
        <a class="ts-name" href="#/sample/${encodeURIComponent(o.key)}"><b>${esc(o.title)}</b><small>${esc(o.artist)}</small></a>
        <span class="ts-bar"><i style="width:${Math.round((o.albums / top.originals[0].albums) * 100)}%"></i></span>
        <span class="ts-count">${nf(o.albums)}장</span>
        <div class="lin-shared">${o.uses.slice(0, 6).map((u) => `<a href="#/album/${encodeURIComponent(u.item.id)}" title="${esc(`${u.item.title} — ${u.item.artists.join(", ")} · ${u.track}`)}">${sleeve(u.item, "sm")}</a>`).join("")}</div>
      </li>`).join("")}</ol></section>` : ""}
    <section class="panel"><div class="panel-head"><h2>최근 수집한 문서</h2><span class="muted small">최근 ${d.recent_documents.length}건</span></div>
      <div class="table-wrap"><table><thead><tr><th>앨범</th><th>문서</th><th>출처</th><th>청크</th><th>검색어</th><th>색인 시각</th></tr></thead><tbody>
      ${d.recent_documents.map((r) => `<tr><td><a href="#/album/${encodeURIComponent(r.item_id)}">${esc(r.album)}</a></td>
        <td><a href="${safeUrl(r.url)}" target="_blank" rel="noopener">${esc(r.title)}</a></td><td>${esc(r.source)}</td>
        <td class="num">${nf(r.chunks)}</td><td>${esc(r.query)}</td><td class="num">${esc((r.indexed_at || "").replace("T", " ").slice(0, 16))}</td></tr>`).join("")}
      </tbody></table></div></section>
    <div class="panel-grid">
      <section class="panel"><div class="panel-head"><h2>현재 설정</h2><code>config/settings.json</code></div>
        <dl class="kv">
          <dt>임베딩 모델</dt><dd>${esc(s.embedding_model)}</dd><dt>답변 · 검색어 모델</dt><dd>${esc(s.answer_model)} / ${esc(s.query_model)}</dd>
          <dt>청크 크기 / 중복</dt><dd>${nf(s.chunk_size)} / ${nf(s.chunk_overlap)}자</dd><dt>근거 수 (Top-k)</dt><dd>메타데이터 1 + 문서 ${esc(s.top_k)}</dd>
          <dt>검색 방식</dt><dd>${s.search_type === "mmr" ? "MMR" : "유사도"} + 한 · 영 두 갈래 검색 병합(${s.fusion === "rrf" ? "순위 융합 RRF" : s.fusion === "min" ? "최소 거리" : "최소 거리 · 순위 융합 교차"})</dd>
          <dt>MMR 후보 / λ</dt><dd>${esc(s.mmr_fetch_k)} / ${esc(s.mmr_lambda)}</dd>
          <dt>인물 문서 거리 보정</dt><dd>+${esc(s.entity_penalty)}</dd></dl></section>
      <section class="panel"><div class="panel-head"><h2>RAG 파이프라인</h2><span class="muted small">LangGraph</span></div>
        <ol class="flow">
          <li><b>문서 수집</b><span>앨범 문서(위키 한 · 영 + MusicBrainz) 확보 → 프롬프트 1 검색어 · 영어 검색문 → 위키백과 검색 → 프롬프트 2 선별 → 청킹 · 색인</span></li>
          <li><b>retrieve 노드</b><span>앨범 메타데이터 1건 + 앨범 범위 문서 검색(한국어 질문 · 영어 검색문) → 병합 · 중복 제거</span></li>
          <li><b>generate 노드</b><span>프롬프트 3(질의응답 · 청취 가이드 · 사실 판정) → 근거 번호 인용 → 스트리밍</span></li>
        </ol></section>
    </div>
    <section class="panel sources-md"><div class="panel-head"><h2>데이터 출처와 이용 조건</h2><code>data/SOURCES.md</code></div>
      <div class="md">${markdown(d.sources_markdown.replace(/^# .*\n/, ""))}</div></section>`;
}

let collectionTimer = 0;

// ---------------------------------------------------------------- 라우팅
function route() {
  const hash = location.hash.replace(/^#/, "") || "/";
  const [, view, id] = hash.split("/");
  const subjectRoute = (view === "people" || view === "sample") && id;
  state.view = subjectRoute ? "archive" : ["explore", "collection", "people"].includes(view) ? view : "archive";
  document.body.classList.toggle("view-explore", state.view !== "archive");   // 근거 패널이 필요 없는 화면
  document.body.classList.toggle("view-landing", state.view === "archive" && !(view === "album" && id) && !subjectRoute);
  const navView = subjectRoute ? (view === "people" ? "people" : "collection") : state.view;
  document.querySelectorAll(".tab").forEach((t) => t.setAttribute("aria-current", t.dataset.view === navView ? "page" : "false"));
  $("#archiveView").hidden = state.view !== "archive";
  $("#exploreView").hidden = state.view !== "explore";
  $("#collectionView").hidden = state.view !== "collection";
  $("#peopleView").hidden = state.view !== "people";

  if (state.view === "people") renderPeople();
  clearInterval(collectionTimer);
  if (state.view === "collection") { renderCollection(); collectionTimer = setInterval(renderCollection, 5000); }
  closeDrawers();
  if (state.view !== "archive") $("#main").scrollTop = 0;   // 다른 화면으로 오면 맨 위부터
  if (!(state.view === "archive" && view === "album" && id)) listen.itemId = null; // 재생은 멈추지 않는다 (백그라운드)
  if (!subjectRoute) {   // 인물 · 원곡 대화를 벗어나면 앨범 모드로 되돌린다
    state.subject = null;
    if (SUBJECT_MODES.includes(state.mode)) state.mode = "qa";
  }
  if (state.view === "archive") {
    if (subjectRoute) openSubject(view === "people" ? "person" : "sample", decodeURIComponent(hash.split("/").slice(2).join("/")));
    else if (view === "album" && id) openAlbum(decodeURIComponent(id));
    else { state.itemId = null; state.detail = null; $("#albumView").hidden = true; $("#landing").hidden = false; renderAlbumList(); renderLanding(); }
  }
  renderChatList();   // 지금 열린 대화를 목록에서 표시
}

// ---------------------------------------------------------------- 설정 대화상자
function initSettings() {
  const dlg = $("#settings");
  const range = $("#topK");
  const out = $("#topKOut");
  const show = () => { out.textContent = Number(range.value) ? range.value : "기본값"; };
  $("#settingsBtn").addEventListener("click", () => {
    dlg.querySelectorAll('input[name="search_type"]').forEach((r) => { r.checked = r.value === (state.prefs.search_type || ""); });
    range.value = state.prefs.top_k || 0;
    show();
    dlg.showModal();
  });
  range.addEventListener("input", () => { if (Number(range.value) === 1) range.value = 2; show(); });
  dlg.addEventListener("close", () => {
    state.prefs = { search_type: dlg.querySelector('input[name="search_type"]:checked')?.value || null, top_k: Number(range.value) || null };
    store.set("prefs", state.prefs);
  });
}

// ---------------------------------------------------------------- 이벤트
function bind() {
  window.addEventListener("hashchange", route);
  $("#albumSearch").addEventListener("input", () => renderAlbumList({ reset: true }));
  $("#comparePick").addEventListener("click", (e) => {
    if (e.target.closest("#compareClear")) { state.compareWith = null; renderComparePick(); $("#compareSearch")?.focus(); return; }
    const chip = e.target.closest(".cp-chip");
    if (chip) setCompare(chip.dataset.compare);
  });
  $("#comparePick").addEventListener("change", (e) => {
    if (e.target.id !== "compareSearch") return;
    const id = compareOptions?.get(e.target.value);
    if (id && id !== state.itemId) setCompare(id);
  });
  $("#albumSort").addEventListener("change", (e) => setRailFilter({ sort: e.target.value }));
  $("#albumDecade").addEventListener("change", (e) => setRailFilter({ decade: e.target.value }));
  $("#tagChips").addEventListener("click", (e) => {
    if (e.target.closest("#tagClear")) { setRailFilter({ decade: "", style: "", region: "" }); return; }
    const chip = e.target.closest(".tag-chip");
    if (chip) setRailFilter({ [chip.dataset.group]: railFilter[chip.dataset.group] === chip.dataset.tag ? "" : chip.dataset.tag });
  });
  $("#lineage").addEventListener("click", (e) => {
    if (e.target.closest("#lineageToggle")) {
      lineage.open = !lineage.open;
      store.set("lineageOpen", lineage.open);
      renderLineage();
      return;
    }
    const ask = e.target.closest(".lin-ask");
    if (ask) {   // 원곡을 누르면 그 샘플에 대한 질문을 입력창에 채운다 (보내기 전에 고칠 수 있게)
      state.mode = "qa";
      renderModes();
      syncComposer();
      const ta = $("#prompt");
      ta.value = `“${ask.dataset.track}”은 ${ask.dataset.artist}의 “${ask.dataset.title}”을 어떻게 샘플링했어?`;
      ta.dispatchEvent(new Event("input"));
      ta.focus();
      $("#composer").scrollIntoView({ behavior: "smooth", block: "center" });
    }
  });
  $("#lineage").addEventListener("mouseover", (e) => highlightOriginal(e.target.closest(".lin-orig")?.dataset.key || null));
  $("#lineage").addEventListener("mouseleave", () => highlightOriginal(null));
  window.addEventListener("resize", () => { if (lineage.open && lineage.data) drawWires(); });
  $("#albumList").addEventListener("click", (e) => {
    if (!e.target.closest("#albumMore")) return;
    albumLimit += ALBUM_PAGE;
    renderAlbumList();
  });
  document.addEventListener("input", (e) => {
    if (e.target.id === "volRange") { const v = Number(e.target.value); audio.volume = v; audio.muted = v === 0; }
  });
  document.addEventListener("click", (e) => {
    const vtoggle = e.target.closest("[data-vtoggle]");
    if (vtoggle) {   // 검증 배지: 답변 전체 판정 표시 켜기 / 끄기 (켤 때 라이너 노트의 검증 탭도 연다)
      const i = Number(vtoggle.dataset.vtoggle);
      const m = chat()[i];
      if (!m?.verify?.claims) return;
      m.verifyAll = !m.verifyAll;
      $(`#thread .answer[data-index="${i}"]`)?.classList.toggle("verify-all", m.verifyAll);
      vtoggle.setAttribute("aria-pressed", String(m.verifyAll));
      if (m.verifyAll) { state.active = i; state.notesTab = "verify"; renderNotes(); openNotes(); }
      return;
    }
    const mark = e.target.closest(".vc");
    if (mark && !e.target.closest(".cite") && claimMarkActive(mark)) { focusClaimCard(mark); return; }
    const card = e.target.closest(".claim[data-claim]");
    if (card && !e.target.closest(".cite")) { focusClaimSentence(Number(card.dataset.claim)); return; }
    const retry = e.target.closest("[data-retry], [data-edit]");
    if (retry && !state.busy) {   // 실패한 질문: 같은 질문 다시 보내기 / 입력창으로 되돌리기 (실패한 질문 · 오류 한 쌍을 지운다)
      const msgs = chat();
      const i = Number(retry.dataset.retry ?? retry.dataset.edit);
      const q = msgs[i - 1];
      if (i !== msgs.length - 1 || q?.role !== "user") return;
      msgs.splice(i - 1, 2);
      if (state.mode !== q.mode) { state.mode = q.mode; renderModes(); }
      if (q.compare) state.compareWith = q.compare.id;
      if (retry.dataset.retry != null) { ask(q.text); return; }
      saveChats(); renderThread(); syncComposer();
      const ta = $("#prompt"); ta.value = q.text; ta.focus(); ta.dispatchEvent(new Event("input"));
      return;
    }
    const regen = e.target.closest("[data-regen]");
    if (regen && !state.busy) {   // 저장된 답변 → 같은 질문을 새로 생성 (마지막 질문 · 답변 쌍을 바꾼다)
      const msgs = chat();
      const i = Number(regen.dataset.regen);
      const q = msgs[i - 1];
      if (i !== msgs.length - 1 || q?.role !== "user") return;
      msgs.splice(i - 1, 2);
      if (state.mode !== q.mode) { state.mode = q.mode; renderModes(); }
      if (q.compare) state.compareWith = q.compare.id;
      ask(q.text, { fresh: true });
      return;
    }
    const fchip = e.target.closest(".fchip");
    if (fchip) {   // 이어서 물어보기 칩 → 앨범은 질의응답, 인물 · 원곡은 그 대상의 모드로 바로 보낸다
      const mode = state.subject ? state.subject.kind : "qa";
      if (state.mode !== mode) { state.mode = mode; renderModes(); }
      ask(fchip.dataset.followup);
      return;
    }
    const track = e.target.closest(".track");
    if (track && !e.target.closest("a")) { playFromDeck(Number(track.dataset.track)); return; }
    if (e.target.closest("#listen .turntable")) { togglePlay(); return; }   // 턴테이블을 눌러도 재생 · 정지
    const albumLink = e.target.closest("[data-album]");
    if (albumLink) { location.hash = `#/album/${encodeURIComponent(albumLink.dataset.album)}`; return; }
    const seek = e.target.closest("#seek");
    if (seek && player.index >= 0) {
      const r = seek.getBoundingClientRect();
      audio.currentTime = ((e.clientX - r.left) / r.width) * (Number.isFinite(audio.duration) ? audio.duration : 30);
      return;
    }
    const t = e.target.closest("button, a");
    if (!t) return;
    if (t.id === "playBtn") { togglePlay(); return; }
    if (t.id === "miniPlay") { toggleMini(); return; }
    if (t.id === "muteBtn" || t.id === "miniMute") { toggleMute(); return; }
    if (t.id === "miniNext") { nextTrack(); return; }
    if (t.id === "miniOpen" && player.itemId) { location.hash = `#/album/${encodeURIComponent(player.itemId)}`; return; }
    if (t.id === "nextBtn") { nextTrack(); return; }
    if (t.id === "listBtn") { player.open = !player.open; updateDeck(); return; }
    if (t.matches(".album-item, .card, .record")) { location.hash = `#/album/${encodeURIComponent(t.dataset.id)}`; return; }
    if (t.matches(".mode-tab")) { state.mode = t.dataset.mode; renderModes(); syncComposer(); $("#prompt").focus(); return; }
    if (t.dataset.suggest) { ask(t.dataset.suggest); return; }
    if (t.dataset.dig) { dig(t.dataset.dig); return; }
    if (t.matches(".cite")) { const idx = Number(t.closest(".answer")?.dataset.index); if (!Number.isNaN(idx)) focusEvidence(idx, Number(t.dataset.n)); return; }
    if (t.dataset.open) { state.active = Number(t.dataset.open); state.notesTab = t.dataset.tab; renderNotes(); openNotes(); return; }
    if (t.closest("#notesTabs")) { state.notesTab = t.dataset.tab; renderNotes(); return; }
    if (t.matches(".more")) { const card = t.closest(".ev"); card.classList.toggle("open"); t.textContent = card.classList.contains("open") ? "접기" : "더 보기"; }
  });
  $("#composer").addEventListener("submit", (e) => { e.preventDefault(); const ta = $("#prompt"); const v = ta.value; ta.value = ""; ta.style.height = ""; ask(v); });
  $("#prompt").addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#composer").requestSubmit(); }
  });
  $("#prompt").addEventListener("input", (e) => { e.target.style.height = "auto"; e.target.style.height = `${Math.min(e.target.scrollHeight, 160)}px`; });
  $("#digForm").addEventListener("submit", (e) => { e.preventDefault(); dig($("#digInput").value); });
  $("#clearChat").addEventListener("click", () => {
    delete state.chats[state.itemId]; delete state.chatMeta[state.itemId]; state.active = null;
    saveChats(); renderThread(); renderNotes(); syncComposer();
  });
  $("#rail").addEventListener("click", (e) => {
    const tab = e.target.closest(".rail-tabs [role=tab]");
    if (tab) { setRailTab(tab.dataset.rail); return; }
    const del = e.target.closest("[data-chat-del]");
    if (del) {   // 목록에서 대화 지우기 (지금 열린 대화면 화면도 비운다)
      const id = del.dataset.chatDel;
      delete state.chats[id]; delete state.chatMeta[id];
      if (id === state.itemId && !state.busy) { state.active = null; renderThread(); renderNotes(); syncComposer(); }
      saveChats();
    }
  });
  $("#notesToggle").addEventListener("click", () => { renderNotes(); document.body.classList.add("notes-open"); $("#scrim").hidden = false; });
  $("#notesClose").addEventListener("click", closeDrawers);
  $("#scrim").addEventListener("click", closeDrawers);
  $("#railToggle").addEventListener("click", () => {
    const open = !document.body.classList.contains("rail-open");
    closeDrawers();
    if (open) { document.body.classList.add("rail-open"); $("#scrim").hidden = false; $("#railToggle").setAttribute("aria-expanded", "true"); }
  });
  document.body.insertAdjacentHTML("beforeend", '<div id="citeTip" class="cite-tip" role="tooltip" hidden></div>');
  // 터치 화면에는 호버가 없다: 근거 번호를 누르면 라이너 노트(서랍)가 그 근거를 펼치므로 말풍선은 띄우지 않는다
  const touch = matchMedia("(hover: none)").matches;
  document.addEventListener("mouseover", (e) => { const c = e.target.closest?.(".cite"); if (c && !touch) showTip(c); });
  // 검증 문장 ↔ 검증 카드 (답변 · 라이너 노트 양쪽에서 같은 문장을 함께 강조)
  new MutationObserver(markAllClaims).observe($("#thread"), { childList: true });
  document.addEventListener("mouseover", (e) => {
    const mark = e.target.closest?.(".vc");
    if (mark && !e.target.closest(".cite") && claimMarkActive(mark)) {
      setClaimFocus(mark.closest(".answer").dataset.index, mark.dataset.claim, true);
      if (!touch) showClaimTip(mark);
    }
    const card = e.target.closest?.("#notesBody .claim[data-claim]");
    if (card) setClaimFocus(state.active, card.dataset.claim, true);
  });
  document.addEventListener("mouseout", (e) => {
    const mark = e.target.closest?.(".vc");
    if (mark && !mark.contains(e.relatedTarget)) { setClaimFocus(mark.closest(".answer").dataset.index, mark.dataset.claim, false); if (!e.relatedTarget?.closest?.(".cite")) hideTip(); }
    const card = e.target.closest?.("#notesBody .claim[data-claim]");
    if (card && !card.contains(e.relatedTarget)) setClaimFocus(state.active, card.dataset.claim, false);
  });
  document.addEventListener("mouseout", (e) => { if (e.target.closest?.(".cite") && !e.relatedTarget?.closest?.(".cite")) hideTip(); });
  document.addEventListener("focusin", (e) => { if (e.target.matches?.(".cite") && !touch) showTip(e.target); });
  document.addEventListener("focusout", (e) => { if (e.target.matches?.(".cite")) hideTip(); });
  $("#main").addEventListener("scroll", hideTip, { passive: true });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") { closeDrawers(); hideTip(); }
    if (e.key === "Enter" && e.target.matches?.("#notesBody .claim[data-claim]")) focusClaimSentence(Number(e.target.dataset.claim));
    const track = e.target.closest?.(".track");
    if (track && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); playFromDeck(Number(track.dataset.track)); }
  });
}

// ---------------------------------------------------------------- 시작
async function main() {
  bind();
  initSettings();
  renderDigExamples();
  await loadStatus();
  state.items = await api("/api/items").catch(() => []);
  state.items.forEach((it, i) => { it._rank = i; });
  tagCatalog = await api("/api/tags").catch(() => []);
  renderTagChips();
  renderAlbumList();
  setRailTab(state.railTab === "chats" ? "chats" : "crate");
  if (!location.hash && store.get("itemId", null)) location.hash = `#/album/${store.get("itemId")}`;
  else route();
}

main();
