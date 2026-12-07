/* =====================================================================
   Story Engine — frontend
   Ideas -> Story -> Image -> Publish. Keys never live in the browser:
   the server keeps them and only tells us whether they are set.
   ===================================================================== */
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

const IMAGE_MODES = { none: "No image", low: "Draft", medium: "HD", high: "Ultra" };

const state = {
  demo: document.body.classList.contains("is-demo"),
  hasKey: false,
  keyHint: "",
  model: localStorage.getItem("se_model") || "",
  examples: "",
  fbPageId: "",
  hasFbToken: false,
  fbTokenHint: "",
  fbPageName: "",
  imgMode: localStorage.getItem("se_img_mode") || "medium",
  ideas: [],
  selected: new Set(),
  seenIdeas: [],
  results: [], // { title, story, image_prompt, image, imageState, published }
  stats: { ideas: 0, stories: 0, images: 0, published: 0 },
  publishing: null,
};

/* ------------------------------ init ------------------------------ */
window.addEventListener("DOMContentLoaded", async () => {
  bind();
  setImgMode(state.imgMode);
  setStep(1);
  try {
    const cfg = await fetch("/api/config").then((r) => r.json());
    state.demo = !!cfg.demo;
    state.hasKey = !!cfg.has_api_key;
    state.keyHint = cfg.api_key_hint || "";
    state.model = state.model || cfg.model || "gpt-4o";
    state.examples = cfg.examples || "";
    state.fbPageId = cfg.fb_page_id || "";
    state.hasFbToken = !!cfg.has_fb_token;
    state.fbTokenHint = cfg.fb_token_hint || "";
  } catch {
    toast("Could not reach the app server. Is it running?", true);
  }
  renderStatus();
  renderVoiceNote();
  if (location.hash === "#settings") openSettings("openai");
});

function bind() {
  $("#askForm").addEventListener("submit", (e) => { e.preventDefault(); genIdeas(); });
  $("#moreIdeasBtn").onclick = () => genIdeas();
  $("#writeBtn").onclick = writeStories;
  $("#restartBtn").onclick = restart;
  $$("#imgMode button").forEach((b) => (b.onclick = () => setImgMode(b.dataset.q)));
  $$("[data-goto]").forEach((b) => (b.onclick = () => gotoStep(+b.dataset.goto)));

  document.addEventListener("click", (e) => {
    const open = e.target.closest("[data-open-settings]");
    if (open) { openSettings(open.dataset.openSettings); return; }
    const close = e.target.closest("[data-close]");
    if (close) { closeOverlay(close.closest(".overlay")); return; }
    if (e.target.classList.contains("overlay")) closeOverlay(e.target);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $$(".overlay:not(.hidden)").forEach(closeOverlay);
  });

  $("#saveSettings").onclick = saveSettings;
  $("#fbCheckBtn").onclick = checkFacebook;
  $("#modelSelect").onchange = () => {
    const custom = $("#modelSelect").value === "__custom__";
    $("#modelCustom").classList.toggle("hidden", !custom);
    if (custom) $("#modelCustom").focus();
  };
  $("#examplesInput").oninput = () => countExamples($("#examplesInput").value);
  $("#publishBtn").onclick = doPublish;
  $("#pubRetry").onclick = doPublish;
}

/* ------------------------------ status ------------------------------ */
function renderStatus() {
  const ai = state.demo || state.hasKey;
  const fb = state.demo || (state.fbPageId && state.hasFbToken);
  $("#chipAI").className = "chip " + (ai ? "on" : "off");
  $("#chipFB").className = "chip " + (fb ? "on" : "off");
  $("#chipAI").title = state.demo ? "Demo mode: no key needed" : ai ? "OpenAI key is set" : "Add your OpenAI key";
  $("#chipFB").title = state.demo ? "Demo mode: nothing is posted" : fb ? "Page is connected" : "Add your Page to publish";
  $("#aiPill").textContent = state.hasKey ? `saved ${state.keyHint}` : state.demo ? "demo" : "not set";
  $("#aiPill").classList.toggle("on", ai);
  $("#fbPill").textContent = state.fbPageId && state.hasFbToken ? "saved" : state.demo ? "demo" : "not set";
  $("#fbPill").classList.toggle("on", !!fb);
}

function renderVoiceNote() {
  const n = splitExamples(state.examples).length;
  $("#voiceNote").textContent = n
    ? `Voice learned from ${n} example post${n === 1 ? "" : "s"} · model ${state.model}`
    : `No example posts yet · model ${state.model}`;
}

function splitExamples(text) {
  return (text || "").split(/\n\s*\n/).map((s) => s.trim()).filter((s) => s.length > 40);
}
function countExamples(text) {
  const n = splitExamples(text).length;
  $("#exCount").textContent = n ? `· ${n} post${n === 1 ? "" : "s"}` : "";
}

function bumpStat(key, by = 1) {
  state.stats[key] += by;
  const el = $("#stat" + key[0].toUpperCase() + key.slice(1));
  el.textContent = state.stats[key];
  el.classList.remove("bump");
  void el.offsetWidth;
  el.classList.add("bump");
}

/* ------------------------------ stepper ------------------------------ */
let currentStep = 1;
function setStep(n, busy = false) {
  currentStep = n;
  $$(".fstep").forEach((li) => {
    const s = +li.dataset.step;
    li.classList.toggle("is-active", s === n);
    li.classList.toggle("is-done", s < n);
    li.classList.toggle("is-busy", s === n && busy);
  });
  $("#flowFill").style.width = ((n - 1) / 3) * 100 + (busy ? 12 : 0) + "%";
}
function gotoStep(n) {
  if (n === 1) $("#stageIdeas").scrollIntoView({ behavior: "smooth" });
  else if (!$("#stageStories").classList.contains("hidden")) $("#stageStories").scrollIntoView({ behavior: "smooth" });
}

/* ------------------------------ step 1: ideas ------------------------------ */
function canGenerate() {
  if (state.demo || state.hasKey) return true;
  openSettings("openai");
  toast("Add your OpenAI key first.", true);
  return false;
}

async function genIdeas() {
  if (!canGenerate()) return;
  const btn = $("#genIdeasBtn");
  busy(btn, true);
  $("#moreIdeasBtn").disabled = true;
  setStep(1, true);
  const grid = $("#ideasGrid");
  grid.innerHTML = Array.from({ length: 6 }, (_, i) =>
    `<div class="idea-skel" style="animation-delay:${i * 0.05}s"><div class="skel"></div><div class="skel"></div></div>`).join("");
  $("#ideasHead").classList.remove("hidden");
  try {
    const res = await api("/api/ideas", {
      model: state.model,
      examples: state.examples,
      topic: $("#topicInput").value.trim(),
      count: 10,
      exclude: state.seenIdeas,
    });
    state.ideas = res.ideas;
    state.selected.clear();
    state.seenIdeas.push(...res.ideas.map((i) => i.title));
    bumpStat("ideas", res.ideas.length);
    renderIdeas();
    $("#dock").classList.remove("hidden");
  } catch (e) {
    grid.innerHTML = errorState("No ideas this time.", e.message, "retryIdeas");
    $("#retryIdeas").onclick = genIdeas;
  } finally {
    busy(btn, false);
    $("#moreIdeasBtn").disabled = false;
    setStep(1);
  }
}

function renderIdeas() {
  const grid = $("#ideasGrid");
  grid.innerHTML = "";
  state.ideas.forEach((idea, i) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = "idea";
    b.style.animationDelay = i * 0.045 + "s";
    b.setAttribute("aria-pressed", "false");
    b.innerHTML = `<span class="idea-n">${String(i + 1).padStart(2, "0")}</span><span class="idea-t">${esc(idea.title)}</span><span class="idea-box"></span>`;
    b.onclick = () => {
      const on = !state.selected.has(idea.title);
      on ? state.selected.add(idea.title) : state.selected.delete(idea.title);
      b.classList.toggle("sel", on);
      b.setAttribute("aria-pressed", String(on));
      updateSelection();
    };
    grid.appendChild(b);
  });
  updateSelection();
}

function updateSelection() {
  const n = state.selected.size;
  $("#selCount").textContent = `${n} selected`;
  $("#writeBtn").disabled = n === 0;
  $("#writeBtn .btn-label").textContent = n > 1 ? `Write ${n} stories` : "Write story";
}

function setImgMode(q) {
  if (!IMAGE_MODES[q]) q = "medium";
  state.imgMode = q;
  localStorage.setItem("se_img_mode", q);
  $$("#imgMode button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.q === q)));
}

/* ------------------------------ steps 2-3: story + image ------------------------------ */
async function writeStories() {
  if (!canGenerate()) return;
  const titles = [...state.selected];
  if (!titles.length) return;
  const btn = $("#writeBtn");
  busy(btn, true);
  setStep(2, true);

  const list = $("#storyList");
  $("#stageStories").classList.remove("hidden");
  const skeletons = titles.map((t, i) => {
    const el = document.createElement("article");
    el.className = "spread";
    el.style.animationDelay = i * 0.08 + "s";
    el.innerHTML = `
      <div class="paper is-loading">
        <div class="paper-meta">Writing · ${esc(t)}</div>
        <div class="skel h"></div>
        ${'<div class="skel"></div>'.repeat(4)}<div class="skel s"></div>
        ${'<div class="skel"></div>'.repeat(3)}<div class="skel s"></div>
        <div class="writing"><span class="quill"></span>Finding the hook, building the story…</div>
      </div>
      <div class="side"><div class="frame"><div class="frame-state"><b>Image comes next</b><span>Once the story is written</span></div></div></div>`;
    list.prepend(el);
    return el;
  });
  skeletons[0].scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    const res = await api("/api/stories", { model: state.model, examples: state.examples, titles });
    skeletons.forEach((s) => s.remove());
    const fresh = res.results.map((r) => ({ ...r, image: "", imageState: "idle", published: false }));
    state.results.unshift(...fresh);
    bumpStat("stories", fresh.length);
    fresh.slice().reverse().forEach((r) => list.prepend(renderSpread(r)));
    if (res.warning) toast("Some stories were skipped: " + res.warning, true);
    setStep(3);
    list.firstElementChild?.scrollIntoView({ behavior: "smooth", block: "start" });
    // clear the selection so the next batch starts clean
    state.selected.clear();
    $$("#ideasGrid .idea.sel").forEach((b) => b.classList.remove("sel"));
    updateSelection();
    if (state.imgMode !== "none") {
      for (const r of fresh) await makeImage(r);
    }
  } catch (e) {
    skeletons.forEach((s) => s.remove());
    toast(e.message, true);
    setStep(1);
    if (!state.results.length) $("#stageStories").classList.add("hidden");
  } finally {
    busy(btn, false);
  }
}

function storyHTML(text) {
  const blocks = (text || "")
    .split(/\n\s*[·•]\s*\n|\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
  return blocks
    .map((p, i) => (i ? '<p class="orn" aria-hidden="true">· · ·</p>' : "") + `<p>${esc(p).replace(/\n/g, "<br>")}</p>`)
    .join("");
}

function wordCount(t) {
  return (t || "").split(/\s+/).filter(Boolean).length;
}

function renderSpread(r) {
  const el = document.createElement("article");
  el.className = "spread";
  r.el = el;
  const words = wordCount(r.story);
  el.innerHTML = `
    <div class="paper">
      <div class="paper-meta"><span>${words} words · ${Math.max(1, Math.round(words / 220))} min read</span><span class="badge-pub hidden" data-pub-badge>● Published</span></div>
      <h3>${esc(r.title)}</h3>
      <div class="prose clamped" data-prose>${storyHTML(r.story)}</div>
      <button class="more" type="button" data-more>Read the whole story</button>
      <div class="paper-tools">
        <button class="ptool" type="button" data-copy>
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/></svg>
          <span>Copy story</span></button>
        <button class="ptool ptool-pub" type="button" data-publish>
          <svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/></svg>
          <span>Publish…</span></button>
      </div>
    </div>
    <div class="side">
      <div class="frame" data-frame></div>
      <div class="side-tools" data-side-tools></div>
      <details class="prompt">
        <summary>Image prompt</summary>
        <div class="prompt-body"><pre>${esc(r.image_prompt || "No prompt came back.")}</pre>
          <button class="btn btn-ghost btn-sm" type="button" data-copy-prompt>Copy prompt</button></div>
      </details>
    </div>`;

  $("[data-more]", el).onclick = (e) => {
    const p = $("[data-prose]", el);
    const open = p.classList.toggle("clamped");
    e.currentTarget.textContent = open ? "Read the whole story" : "Show less";
  };
  $("[data-copy]", el).onclick = (e) => copy(r.story, e.currentTarget, "Copied");
  $("[data-copy-prompt]", el).onclick = (e) => copy(r.image_prompt, e.currentTarget, "Copied");
  $("[data-publish]", el).onclick = () => openPublish(r);
  renderFrame(r);
  return el;
}

function renderFrame(r) {
  const frame = $("[data-frame]", r.el);
  const tools = $("[data-side-tools]", r.el);
  frame.className = "frame";
  tools.innerHTML = "";
  clearInterval(r.timer);

  if (r.imageState === "loading") {
    frame.classList.add("is-loading");
    frame.innerHTML = `<div class="frame-state"><span class="lens"></span><b>Developing the image</b><span>${IMAGE_MODES[r.quality] || "HD"} · portrait 3:4</span><span class="timer" data-timer>0s</span></div>`;
    const t0 = Date.now();
    r.timer = setInterval(() => {
      const t = $("[data-timer]", frame);
      if (t) t.textContent = Math.round((Date.now() - t0) / 1000) + "s";
    }, 1000);
  } else if (r.imageState === "ready") {
    frame.innerHTML = `<img src="${r.image}" alt="Image for: ${esc(r.title)}" />${state.demo ? '<span class="frame-tag">Demo image</span>' : ""}`;
    tools.innerHTML = `
      <button class="btn btn-ghost btn-sm" type="button" data-dl>Download</button>
      <button class="btn btn-ghost btn-sm" type="button" data-regen>New image</button>`;
    $("[data-dl]", tools).onclick = () => download(r.image, slug(r.title) + (r.image.startsWith("data:") ? ".png" : r.image.endsWith(".svg") ? ".svg" : ".png"));
    $("[data-regen]", tools).onclick = () => makeImage(r);
  } else if (r.imageState === "error") {
    frame.classList.add("is-error");
    frame.innerHTML = `<div class="frame-state"><b>The image did not come out</b><span>${esc(r.imageError || "")}</span><button class="btn btn-ghost btn-sm" type="button" data-retry>Try again</button></div>`;
    $("[data-retry]", frame).onclick = () => makeImage(r);
  } else {
    frame.innerHTML = `<div class="frame-state"><b>No image yet</b><span>Portrait 3:4, written from the image prompt below.</span><button class="btn btn-primary btn-sm" type="button" data-make>Generate image</button></div>`;
    $("[data-make]", frame).onclick = () => makeImage(r);
  }
}

async function makeImage(r) {
  if (!canGenerate()) return;
  r.quality = state.imgMode === "none" ? "medium" : state.imgMode;
  r.imageState = "loading";
  renderFrame(r);
  setStep(3, true);
  try {
    const res = await api("/api/image", { prompt: r.image_prompt, quality: r.quality });
    r.image = res.b64 ? `data:image/png;base64,${res.b64}` : res.url;
    r.imageState = "ready";
    bumpStat("images");
  } catch (e) {
    r.imageState = "error";
    r.imageError = e.message;
  }
  renderFrame(r);
  setStep(3);
}

/* ------------------------------ step 4: publish ------------------------------ */
function openPublish(r) {
  state.publishing = r;
  const ov = $("#publishOverlay");
  showPubState("confirm");
  $("#fbPageName").textContent = state.demo ? "Your Page (demo)" : state.fbPageName || "Your Page";
  $("#fbCaption").textContent = r.story;
  $("#fbImg").innerHTML = r.image ? `<img src="${r.image}" alt="" />` : "";
  const words = wordCount(r.story);
  $("#chkStoryNote").textContent = `${words} words`;
  const hasImg = r.imageState === "ready";
  $("#chkImage").classList.toggle("no", !hasImg);
  $("#chkImageText").textContent = hasImg ? "Image attached" : r.imageState === "loading" ? "Image still developing: posts as text only" : "No image: posts as text only";
  const pageOk = state.demo || (state.fbPageId && state.hasFbToken);
  $("#chkPage").classList.toggle("no", !pageOk);
  $("#chkPageText").innerHTML = pageOk ? (state.demo ? "Page connected (demo: nothing is posted)" : "Page connected") : 'Page not set: <a href="#" data-open-settings="facebook">add it in Settings</a>';
  $("#publishBtn").disabled = !pageOk;
  ov.classList.remove("hidden");
  setStep(4);
}

function showPubState(s) {
  $$("#publishOverlay .pub-state").forEach((el) => el.classList.toggle("hidden", el.dataset.state !== s));
}

async function doPublish() {
  const r = state.publishing;
  if (!r) return;
  const btn = $("#publishBtn");
  showPubState("confirm");
  busy(btn, true);
  setStep(4, true);
  try {
    const res = await api("/api/publish", {
      caption: r.story,
      image: r.imageState === "ready" ? r.image : "",
    });
    r.published = true;
    $("[data-pub-badge]", r.el).classList.remove("hidden");
    const pubBtn = $("[data-publish] span", r.el);
    pubBtn.textContent = "Published";
    bumpStat("published");
    $("#doneSub").textContent = res.demo ? "Demo mode: nothing was sent to Facebook." : "It is live on your Page.";
    const link = $("#openPostBtn");
    link.classList.toggle("hidden", !res.url);
    if (res.url) link.href = res.url;
    showPubState("done");
    setStep(4);
    $$(".fstep").forEach((li) => li.classList.add("is-done"));
    $("#flowFill").style.width = "100%";
  } catch (e) {
    $("#pubError").textContent = e.message;
    showPubState("error");
    setStep(4);
  } finally {
    busy(btn, false);
  }
}

/* ------------------------------ settings ------------------------------ */
function openSettings(section) {
  $$(".overlay:not(.hidden)").forEach((o) => o.id !== "settingsOverlay" && closeOverlay(o));
  $("#apiKeyInput").value = "";
  $("#apiKeyInput").placeholder = state.hasKey ? `Saved key ${state.keyHint} · type to replace` : "sk-…";
  applyModel(state.model);
  $("#examplesInput").value = state.examples;
  countExamples(state.examples);
  $("#fbPageInput").value = state.fbPageId;
  $("#fbTokenInput").value = "";
  $("#fbTokenInput").placeholder = state.hasFbToken ? `Saved token ${state.fbTokenHint} · type to replace` : "Needs the pages_manage_posts permission";
  $("#fbCheckResult").classList.add("hidden");
  renderStatus();
  $("#settingsOverlay").classList.remove("hidden");
  const target = { openai: "#setOpenai", voice: "#setVoice", facebook: "#setFacebook" }[section];
  if (target) {
    const g = $(target);
    setTimeout(() => {
      g.scrollIntoView({ behavior: "smooth", block: "start" });
      g.classList.remove("flash"); void g.offsetWidth; g.classList.add("flash");
      $("input", g)?.focus({ preventScroll: true });
    }, 120);
  }
}

function applyModel(model) {
  const sel = $("#modelSelect");
  const known = [...sel.options].some((o) => o.value === model && o.value !== "__custom__");
  sel.value = known ? model : "__custom__";
  $("#modelCustom").classList.toggle("hidden", known);
  $("#modelCustom").value = known ? "" : model || "";
}
function modelFromUI() {
  const v = $("#modelSelect").value;
  return v === "__custom__" ? $("#modelCustom").value.trim() || "gpt-4o" : v;
}

async function saveSettings() {
  const key = $("#apiKeyInput").value.trim();
  const token = $("#fbTokenInput").value.trim();
  const body = {
    model: modelFromUI(),
    examples: $("#examplesInput").value.trim(),
    fb_page_id: $("#fbPageInput").value.trim(),
    api_key: key,
    fb_token: token,
  };
  const btn = $("#saveSettings");
  btn.disabled = true;
  try {
    const r = await fetch("/api/config", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }).then((x) => x.json());
    if (!r.ok) throw new Error("Could not write the settings file.");
    state.model = body.model;
    localStorage.setItem("se_model", state.model);
    state.examples = body.examples;
    state.fbPageId = body.fb_page_id;
    if (key) { state.hasKey = true; state.keyHint = key.length > 8 ? "…" + key.slice(-4) : "set"; }
    if (token) { state.hasFbToken = true; state.fbTokenHint = token.length > 8 ? "…" + token.slice(-4) : "set"; }
    renderStatus();
    renderVoiceNote();
    closeOverlay($("#settingsOverlay"));
    toast("Settings saved on this computer.");
  } catch (e) {
    toast(e.message, true);
  } finally {
    btn.disabled = false;
  }
}

async function checkFacebook() {
  const btn = $("#fbCheckBtn");
  const out = $("#fbCheckResult");
  busy(btn, true);
  out.classList.add("hidden");
  try {
    const r = await api("/api/fb-check", {
      fb_page_id: $("#fbPageInput").value.trim(),
      fb_token: $("#fbTokenInput").value.trim(),
    });
    state.fbPageName = r.page;
    out.className = "check-result ok";
    out.textContent = `Connected to “${r.page}”. Nothing was posted.`;
  } catch (e) {
    out.className = "check-result bad";
    out.textContent = e.message;
  } finally {
    busy(btn, false);
  }
}

/* ------------------------------ misc ------------------------------ */
function restart() {
  state.selected.clear();
  $$("#ideasGrid .idea.sel").forEach((b) => b.classList.remove("sel"));
  updateSelection();
  $("#topicInput").value = "";
  setStep(1);
  $("#stageIdeas").scrollIntoView({ behavior: "smooth" });
  setTimeout(() => $("#topicInput").focus({ preventScroll: true }), 500);
}

function closeOverlay(ov) {
  if (!ov) return;
  ov.classList.add("hidden");
  if (ov.id === "publishOverlay") {
    state.publishing = null;
    setStep(state.results.length ? (state.results.some((r) => r.published) ? 4 : 3) : 1);
    if (state.results.some((r) => r.published)) { $$(".fstep").forEach((li) => li.classList.add("is-done")); $("#flowFill").style.width = "100%"; }
  }
}

function errorState(title, msg, id) {
  return `<div class="errstate"><p><b>${esc(title)}</b>${esc(msg)}</p><button class="btn btn-ghost btn-sm" type="button" id="${id}">Try again</button></div>`;
}

function busy(btn, on) {
  btn.classList.toggle("is-busy", on);
  btn.disabled = on;
}

async function api(url, body) {
  let r;
  try {
    r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  } catch {
    throw new Error("The app server is not answering. Start it again and retry.");
  }
  const txt = await r.text();
  let data;
  try { data = JSON.parse(txt); } catch {
    throw new Error(r.status === 404 ? "This feature is missing on the running server. Restart the app." : `Unexpected answer from the server (${r.status}).`);
  }
  if (!data.ok) throw new Error(data.error || "Something went wrong.");
  return data;
}

async function copy(text, btn, done) {
  try {
    await navigator.clipboard.writeText(text || "");
    const label = $("span", btn) || btn;
    const old = label.textContent;
    label.textContent = done;
    btn.classList.add("ok");
    setTimeout(() => { label.textContent = old; btn.classList.remove("ok"); }, 1500);
  } catch {
    toast("Could not copy. Select the text instead.", true);
  }
}

async function download(src, name) {
  try {
    const blob = await (await fetch(src)).blob();
    const url = URL.createObjectURL(blob);
    const a = Object.assign(document.createElement("a"), { href: url, download: name });
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  } catch {
    toast("Could not download the image.", true);
  }
}

function toast(msg, err) {
  const el = document.createElement("div");
  el.className = "toast" + (err ? " err" : "");
  el.textContent = msg;
  $("#toasts").appendChild(el);
  setTimeout(() => { el.classList.add("out"); setTimeout(() => el.remove(), 400); }, err ? 5200 : 3200);
}

function slug(s) {
  return (s || "story").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 50) || "story";
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
