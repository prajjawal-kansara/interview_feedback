class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

async function errorMessage(res) {
  try {
    const body = await res.json();
    if (typeof body.detail === "string") return body.detail;
  } catch (_) { /* not JSON */ }
  return `Request failed (${res.status})`;
}

async function apiGet(path) {
  const res = await fetch(path);
  if (!res.ok) throw new ApiError(res.status, await errorMessage(res));
  return res.json();
}

const getJob = (id) => apiGet(`/api/jobs/${id}`);
const getTranscript = (id) => apiGet(`/api/jobs/${id}/transcript`);
const videoUrl = (id) => `/api/jobs/${id}/video`;

// fetch() can't report upload progress, so uploads use XMLHttpRequest
function uploadFile(file, onProgress) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/upload");
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(e.loaded / e.total);
    };
    xhr.onload = () => {
      let body = {};
      try { body = JSON.parse(xhr.responseText); } catch (_) {}
      if (xhr.status === 202) return resolve(body);
      const msg = typeof body.detail === "string" ? body.detail : `Upload failed (${xhr.status})`;
      reject(new ApiError(xhr.status, msg));
    };
    xhr.onerror = () => reject(new ApiError(0, "Network error during upload."));
    const form = new FormData();
    form.append("file", file);
    xhr.send(form);
  });
}

const STAGE_LABELS = {
  extracting_audio: "Extracting audio…",
  transcribing: "Transcribing speech (this is the slow part)…",
  saving: "Saving transcript…",
};

function describeStatus(job) {
  if (job.status === "queued") return "Waiting to start…";
  if (job.status === "processing") return STAGE_LABELS[job.stage] || "Processing…";
  if (job.status === "done") return "Done!";
  return "Failed.";
}

// Poll until the job is done. Throws if it fails or the server is unreachable.
async function waitForJob(jobId, onUpdate = () => {}) {
  let failures = 0;
  while (true) {
    let job;
    try {
      job = await getJob(jobId);
      failures = 0;
    } catch (err) {
      if (err.status === 404) throw err;
      if (++failures >= 5) throw new Error("Lost connection to the server.");
      await sleep(2000);
      continue;
    }
    onUpdate(job);
    if (job.status === "done") return job;
    if (job.status === "failed") throw new Error(job.error || "Processing failed.");
    await sleep(1000);
  }
}