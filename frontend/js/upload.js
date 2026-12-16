const MAX_MB = 200; // keep in sync with MAX_UPLOAD_MB in backend/app/config.py
const ALLOWED = [".mp4", ".mov", ".m4v", ".webm", ".mkv"];

const form = document.getElementById("upload-form");
const fileInput = document.getElementById("file");
const submitBtn = document.getElementById("submit");
const progressEl = document.getElementById("progress");
const statusEl = document.getElementById("status");
const errorEl = document.getElementById("error");

function validate(file) {
  if (!file) return "Choose a video file first.";
  const name = file.name.toLowerCase();
  if (!ALLOWED.some((ext) => name.endsWith(ext))) {
    return `Unsupported file type. Allowed: ${ALLOWED.join(", ")}`;
  }
  if (file.size === 0) return "That file is empty.";
  if (file.size > MAX_MB * 1024 * 1024) return `File is too large (max ${MAX_MB} MB).`;
  return null;
}

function setBusy(busy) {
  submitBtn.disabled = busy;
  fileInput.disabled = busy;
  progressEl.hidden = !busy;
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  errorEl.textContent = "";

  const file = fileInput.files[0];
  const problem = validate(file);
  if (problem) {
    errorEl.textContent = problem;
    return;
  }

  setBusy(true);
  progressEl.value = 0;
  statusEl.textContent = "Uploading… 0%";

  try {
    const { job_id } = await uploadFile(file, (fraction) => {
      progressEl.value = fraction;
      statusEl.textContent = `Uploading… ${Math.round(fraction * 100)}%`;
    });

    progressEl.removeAttribute("value"); // indeterminate bar while processing
    await waitForJob(job_id, (job) => {
      statusEl.textContent = describeStatus(job);
    });

    window.location.href = `/player.html?job=${encodeURIComponent(job_id)}`;
  } catch (err) {
    errorEl.textContent = err.message;
    statusEl.textContent = "";
    setBusy(false);
  }
});