const jobId = new URLSearchParams(window.location.search).get("job");

const messageEl = document.getElementById("message");
const layoutEl = document.getElementById("layout");
const videoEl = document.getElementById("video");
const videoErrorEl = document.getElementById("video-error");
const transcriptEl = document.getElementById("transcript");
const metaEl = document.getElementById("meta");

function showMessage(text, isError = false) {
  messageEl.textContent = text;
  messageEl.classList.toggle("error", isError);
}

function formatTime(seconds) {
  const m = Math.floor(seconds / 60);
  const s = Math.floor(seconds % 60);
  return `${m}:${String(s).padStart(2, "0")}`;
}

function renderTranscript(transcript) {
  const fragment = document.createDocumentFragment();

  for (const seg of transcript.segments) {
    const row = document.createElement("div");
    row.className = "segment";
    row.dataset.segment = seg.id;

    const time = document.createElement("button");
    time.type = "button";
    time.className = "time";
    time.textContent = formatTime(seg.start);
    time.dataset.start = seg.start;
    time.dataset.end = seg.end;

    const text = document.createElement("p");
    text.className = "text";

    // Fall back to the whole sentence if a segment has no word timestamps
    const units = seg.words.length
      ? seg.words.map((w) => ({ text: w.word, start: w.start, end: w.end }))
      : [{ text: seg.text, start: seg.start, end: seg.end }];

    for (const u of units) {
      const span = document.createElement("span");
      span.className = "word";
      span.textContent = u.text; // textContent, never innerHTML: transcript text is untrusted
      span.dataset.start = u.start;
      span.dataset.end = u.end;
      text.append(span, " ");
    }

    row.append(time, text);
    fragment.appendChild(row);
  }

  transcriptEl.replaceChildren(fragment);
}

function seekTo(seconds) {
  videoEl.currentTime = Math.max(0, seconds - 0.1); // small lead-in so the first syllable isn't clipped
  videoEl.play().catch(() => {}); // browsers may block autoplay; ignore
}

// One listener for every word and timestamp (event delegation)
transcriptEl.addEventListener("click", (e) => {
  const target = e.target.closest("[data-start]");
  if (target) seekTo(parseFloat(target.dataset.start));
});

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
      `language: ${transcript.language} · model: ${transcript.model}`;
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