const jobId = new URLSearchParams(window.location.search).get("job");

const SEEK_LEAD = 0.1;        // seek this many seconds before a word starts; highlight uses the same offset
const HOLD = 0.5;             // keep a word highlighted this long after it ends (bridges short pauses)
const LOW_CONFIDENCE = 0.5;   // words below this probability get a dotted underline

const messageEl = document.getElementById("message");
const layoutEl = document.getElementById("layout");
const videoEl = document.getElementById("video");
const videoErrorEl = document.getElementById("video-error");
const transcriptEl = document.getElementById("transcript");
const metaEl = document.getElementById("meta");
const followBtn = document.getElementById("follow");
const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// Built once in renderTranscript()
let units = [];      // every word, in order: { el, start, end, key, seg }
let segEls = [];     // one element per segment
let segFirst = [];   // index in `units` of each segment's first word

// Playback state
let activeWord = -1;
let activeSeg = -1;
let lastSeg = -1;    // most recent segment that was active (target of "Jump to current")
let following = true;
let focusIdx = 0;    // which word currently has tabindex=0
let rafId = null;

function showMessage(text, isError = false) {
  messageEl.textContent = text;
  messageEl.classList.toggle("error", isError);
}

function formatTime(seconds) {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

/* ---------- Rendering ---------- */

function wordsOf(seg) {
  // Fall back to the whole sentence if a segment has no word timestamps
  if (!seg.words.length) {
    return [{ text: seg.text, start: seg.start, end: seg.end, probability: null }];
  }
  return seg.words.map((w) => ({
    text: w.word, start: w.start, end: w.end, probability: w.probability,
  }));
}

function renderTranscript(transcript) {
  units = [];
  segEls = [];
  segFirst = [];
  activeWord = activeSeg = lastSeg = -1;
  let lastKey = 0;
  const fragment = document.createDocumentFragment();

  transcript.segments.forEach((seg, segIdx) => {
    const row = document.createElement("div");
    row.className = "segment";

    const time = document.createElement("button");
    time.type = "button";
    time.className = "time";
    time.tabIndex = -1; // keyboard users navigate by word (arrow keys); mouse users get the button
    time.textContent = formatTime(seg.start);
    time.dataset.start = seg.start;
    time.setAttribute("aria-label", `Play from ${formatTime(seg.start)}`);

    const text = document.createElement("p");
    text.className = "text";

    segFirst.push(units.length);
    for (const w of wordsOf(seg)) {
      const span = document.createElement("span");
      span.className = "word";
      span.textContent = w.text; // textContent, never innerHTML: transcript text is untrusted
      span.dataset.start = w.start;
      span.dataset.i = units.length;
      span.setAttribute("role", "button");
      span.tabIndex = -1;

      const prob = w.probability;
      span.title = prob == null
        ? `${w.start.toFixed(2)}s`
        : `${w.start.toFixed(2)}s · confidence ${prob.toFixed(2)}`;
      if (prob != null && prob < LOW_CONFIDENCE) span.classList.add("low");

      // `key` is a non-decreasing start time, so binary search stays valid
      // even if Whisper's word times overlap slightly across a segment boundary
      lastKey = Math.max(lastKey, w.start);
      units.push({ el: span, start: w.start, end: w.end, key: lastKey, seg: segIdx });
      text.append(span, " ");
    }

    row.append(time, text);
    segEls.push(row);
    fragment.appendChild(row);
  });

  transcriptEl.replaceChildren(fragment);
  focusIdx = 0;
  if (units.length) units[0].el.tabIndex = 0; // the single Tab stop (roving tabindex)
}

/* ---------- Highlighting ---------- */

function findWord(t) {
  // Last word whose key <= t, or -1
  let lo = 0, hi = units.length - 1, ans = -1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    if (units[mid].key <= t) { ans = mid; lo = mid + 1; } else { hi = mid - 1; }
  }
  return ans;
}

function updateHighlight() {
  if (!units.length) return;
  const t = videoEl.currentTime + SEEK_LEAD;
  let i = findWord(t);
  if (i >= 0 && t > units[i].end + HOLD) i = -1; // in a pause: highlight nothing

  if (i === activeWord) return;
  if (activeWord >= 0) units[activeWord].el.classList.remove("active");
  activeWord = i;

  let seg = -1;
  if (i >= 0) {
    units[i].el.classList.add("active");
    seg = units[i].seg;
  }

  if (seg !== activeSeg) {
    if (activeSeg >= 0) {
      segEls[activeSeg].classList.remove("active");
      segEls[activeSeg].removeAttribute("aria-current");
    }
    activeSeg = seg;
    if (seg >= 0) {
      lastSeg = seg;
      segEls[seg].classList.add("active");
      segEls[seg].setAttribute("aria-current", "true");
      followSegment(segEls[seg]);
    }
  }
}

function loop() {
  updateHighlight();
  rafId = requestAnimationFrame(loop);
}

function stopLoop() {
  if (rafId !== null) {
    cancelAnimationFrame(rafId);
    rafId = null;
  }
  updateHighlight();
}

videoEl.addEventListener("play", () => { if (rafId === null) loop(); });
videoEl.addEventListener("pause", stopLoop);
videoEl.addEventListener("ended", stopLoop);
videoEl.addEventListener("seeked", updateHighlight);
videoEl.addEventListener("timeupdate", updateHighlight); // scrubbing while paused; hidden tabs pause rAF

/* ---------- Auto-scroll ---------- */

function setFollowing(on) {
  following = on;
  followBtn.hidden = on;
}

function pauseFollowing() {
  if (following && units.length) setFollowing(false);
}

function followSegment(segEl) {
  if (!following) return;
  const pane = transcriptEl;
  const paneTop = pane.getBoundingClientRect().top;
  const rect = segEl.getBoundingClientRect();
  const top = rect.top - paneTop;
  const bottom = rect.bottom - paneTop;
  const h = pane.clientHeight;

  if (top >= h * 0.15 && bottom <= h * 0.7) return; // already comfortably visible

  pane.scrollTo({
    top: Math.max(0, pane.scrollTop + top - h * 0.3),
    behavior: reducedMotion ? "auto" : "smooth",
  });
}

// Anything the user does to scroll the pane themselves stops auto-follow
for (const evt of ["wheel", "touchmove"]) {
  transcriptEl.addEventListener(evt, pauseFollowing, { passive: true });
}
transcriptEl.addEventListener("pointerdown", (e) => {
  if (e.target === transcriptEl) pauseFollowing(); // a press on the pane itself = the scrollbar
});

followBtn.addEventListener("click", () => {
  setFollowing(true);
  if (lastSeg >= 0) followSegment(segEls[lastSeg]);
});

/* ---------- Seeking ---------- */

function seekTo(seconds) {
  const max = Number.isFinite(videoEl.duration) ? videoEl.duration : Infinity;
  videoEl.currentTime = Math.min(Math.max(0, seconds - SEEK_LEAD), max);
  setFollowing(true); // clicking a word means "take me there", so resume following
  updateHighlight();
  videoEl.play().catch(() => {}); // browsers may block autoplay; ignore
}

// One listener for every word and timestamp (event delegation)
transcriptEl.addEventListener("click", (e) => {
  const target = e.target.closest("[data-start]");
  if (target) seekTo(parseFloat(target.dataset.start));
});

/* ---------- Keyboard: roving tabindex over words ---------- */

transcriptEl.addEventListener("focusin", (e) => {
  const el = e.target.closest(".word");
  if (!el) return;
  const i = Number(el.dataset.i);
  if (i !== focusIdx) {
    units[focusIdx].el.tabIndex = -1;
    focusIdx = i;
    el.tabIndex = 0;
  }
});

transcriptEl.addEventListener("keydown", (e) => {
  const el = e.target.closest(".word");
  if (!el) return;
  const i = Number(el.dataset.i);

  let next;
  switch (e.key) {
    case "ArrowRight": next = i + 1; break;
    case "ArrowLeft": next = i - 1; break;
    case "ArrowDown": next = segFirst[units[i].seg + 1]; break; // first word of the next sentence
    case "ArrowUp": next = segFirst[units[i].seg - 1]; break;   // first word of the previous sentence
    case "Enter":
    case " ":
      e.preventDefault(); // stop Space from scrolling the page
      seekTo(units[i].start);
      return;
    default:
      return;
  }

  e.preventDefault();
  if (next !== undefined && next >= 0 && next < units.length) {
    pauseFollowing(); // the user is exploring; don't snap the pane back
    units[next].el.focus();
  }
});

/* ---------- Page load ---------- */

videoEl.addEventListener("error", () => {
  videoErrorEl.textContent =
    "Your browser can't play this video format. The transcript is still available.";
});

async function init() {
  if (!jobId) {
    showMessage("No recording selected. Go back and upload a video.", true);
    return;
  }

  try {
    showMessage("Loading…");
    await waitForJob(jobId, (job) => showMessage(describeStatus(job)));

    const transcript = await getTranscript(jobId);
    videoEl.src = videoUrl(jobId);
    renderTranscript(transcript);

    metaEl.textContent =
      `${formatTime(transcript.duration)} · ${transcript.segments.length} segments · ` +
      `language: ${transcript.language}`;
    layoutEl.hidden = false;
    showMessage("");
  } catch (err) {
    showMessage(
      err.status === 404 ? "This recording doesn't exist (it may have been deleted)." : err.message,
      true
    );
  }
}

init();