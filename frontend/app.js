/**
 * Voice Pipeline Debug Client
 *
 * Connects to:  ws://localhost:8000/api/v1/voice/ws
 *
 * Sends:   raw PCM16, 16 kHz, Mono binary frames
 * Receives: raw PCM16, 22050 Hz, Mono binary frames
 *
 * Audio capture  — ScriptProcessorNode (no extra files needed)
 * Audio playback — Web Audio API (manual PCM decode)
 */

"use strict";

// ─── Constants ────────────────────────────────────────────────────────────────

// Input format the backend expects
const CAPTURE_SAMPLE_RATE = 16000;

// Output format the backend sends (SpeechResponse.sample_rate default)
const PLAYBACK_SAMPLE_RATE = 22050;

// ScriptProcessorNode buffer size (must be power of 2, 256–16384)
const SCRIPT_PROCESSOR_BUFFER = 4096;

// ─── State ────────────────────────────────────────────────────────────────────

let ws = null;                // WebSocket | null
let audioCtx = null;         // AudioContext | null
let micStream = null;        // MediaStream | null
let scriptNode = null;       // ScriptProcessorNode | null
let sourceNode = null;       // MediaStreamAudioSourceNode | null

// Resampling state (linear interpolation)
let resampleBuffer = [];     // accumulated Float32 samples before flush
let resamplePhase = 0.0;     // fractional position in source for linear interp

// Playback queue — schedule PCM16 chunks one after another
let nextPlaybackTime = 0;    // AudioContext time for next chunk start
let responseChunkCount = 0;  // count of binary frames received from backend this turn
let currentSampleRate = 16000; // updated from turn_start JSON frame each turn

// ─── DOM References ───────────────────────────────────────────────────────────

const btnConnect    = document.getElementById("btn-connect");
const btnDisconnect = document.getElementById("btn-disconnect");
const btnStart      = document.getElementById("btn-start");
const btnStop       = document.getElementById("btn-stop");
const btnClearLog   = document.getElementById("btn-clear-log");
const statusEl      = document.getElementById("status");
const transcriptEl  = document.getElementById("transcript");
const logEl         = document.getElementById("log");
const summaryEl     = document.getElementById("summary");
const summarySec    = document.getElementById("summary-section");
const languageSelect = document.getElementById("language-select");

// Initialize dropdown from URL if provided
const params = new URLSearchParams(window.location.search);
let langParam = params.get('language');
if (langParam && languageSelect) {
  if (langParam === 'kn') langParam = 'kn-IN';
  if (langParam === 'hi') langParam = 'hi-IN';
  languageSelect.value = langParam;
}

// ─── Logging ──────────────────────────────────────────────────────────────────

function log(msg, level = "info") {
  const now = new Date().toISOString().replace("T", " ").slice(0, 23);
  const entry = document.createElement("div");
  entry.className = `log-entry ${level}`;
  entry.textContent = `[${now}] ${msg}`;
  logEl.appendChild(entry);
  logEl.scrollTop = logEl.scrollHeight;
}

function logWarn(msg)  { log(msg, "warn");  }
function logError(msg) { log(msg, "error"); }

btnClearLog.addEventListener("click", () => { logEl.innerHTML = ""; });

// ─── Status ───────────────────────────────────────────────────────────────────

function setStatus(label, cssClass) {
  statusEl.textContent = label;
  statusEl.className = `status ${cssClass}`;
}

// ─── Button State Machine ─────────────────────────────────────────────────────

function setUIConnected() {
  btnConnect.disabled    = true;
  btnDisconnect.disabled = false;
  btnStart.disabled      = false;
  btnStop.disabled       = true;
}

function setUIDisconnected() {
  btnConnect.disabled    = false;
  btnDisconnect.disabled = true;
  btnStart.disabled      = true;
  btnStop.disabled       = true;
}

function setUIRecording() {
  btnStart.disabled = true;
  btnStop.disabled  = false;
}

function setUIIdle() {
  btnStart.disabled = false;
  btnStop.disabled  = true;
}

// ─── WebSocket ────────────────────────────────────────────────────────────────

function connect() {
  if (ws && ws.readyState !== WebSocket.CLOSED) {
    logWarn("Already connected or connecting.");
    return;
  }

  const lang = languageSelect ? languageSelect.value : "en";
  const wsUrl = `ws://localhost:8000/api/v1/voice/ws?language=${lang}`;
  log(`Connecting to ${wsUrl}…`);

  try {
    ws = new WebSocket(wsUrl);
    ws.binaryType = "arraybuffer";
  } catch (err) {
    logError(`WebSocket construction failed: ${err.message}`);
    setStatus("Connection Error", "error");
    return;
  }

  ws.addEventListener("open", () => {
    log("Connected");
    setStatus("Connected", "connected");
    setUIConnected();
  });

  ws.addEventListener("message", (event) => {
    if (event.data instanceof ArrayBuffer) {
      const bytes = event.data.byteLength;
      responseChunkCount += 1;
      log(`Audio chunk received (${bytes} bytes) — chunk #${responseChunkCount}`);
      playPCM16Chunk(event.data, currentSampleRate);
    } else {
      // Text frame — parse the metadata frames sent by the backend.
      try {
        const obj = JSON.parse(event.data);

        if (obj.type === "turn_start") {
          currentSampleRate = obj.sample_rate || 16000;
          log(`Turn start — sample rate: ${currentSampleRate} Hz`);
          if (obj.transcript) {
            transcriptEl.textContent = `You: ${obj.transcript}`;
          } else {
            transcriptEl.textContent = "Receiving assistant response…";
          }

        } else if (obj.type === "session_summary") {
          log("Session complete — rendering collected patient data");
          renderSummary(obj.data);

        } else if (obj.transcript) {
          transcriptEl.textContent = `You: ${obj.transcript}`;
        }
      } catch (_) {
        log(`Text frame received: ${event.data}`);
      }
    }
  });

  ws.addEventListener("close", (event) => {
    log(`Connection closed (code ${event.code})`);
    setStatus("Disconnected", "disconnected");
    setUIDisconnected();
    stopRecording();
    ws = null;
  });

  ws.addEventListener("error", () => {
    // The browser never gives detailed WS error info for security reasons
    logError("WebSocket error — check server and CORS settings");
    setStatus("Connection Error", "error");
  });
}

function disconnect() {
  stopRecording();
  if (ws) {
    log("Disconnecting…");
    ws.close();
  }
}

// ─── Microphone Capture ───────────────────────────────────────────────────────

async function startRecording() {
  if (!ws || ws.readyState !== WebSocket.OPEN) {
    logWarn("Not connected. Cannot start recording.");
    return;
  }

  // --- 1. Request microphone access ---
  try {
    micStream = await navigator.mediaDevices.getUserMedia({
      audio: {
        channelCount: 1,
        sampleRate: CAPTURE_SAMPLE_RATE,
        echoCancellation: true,
        noiseSuppression: true,
      },
      video: false,
    });
  } catch (err) {
    if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
      logError("Microphone permission denied. Please allow microphone access.");
    } else if (err.name === "NotFoundError") {
      logError("No microphone found. Please connect a microphone.");
    } else {
      logError(`Microphone error: ${err.message}`);
    }
    return;
  }

  // --- 2. Create AudioContext ---
  try {
    // Request the target sample rate; the browser may silently use its own rate
    // instead, so we track the actual rate and resample manually if needed.
    audioCtx = new (window.AudioContext || window.webkitAudioContext)({
      sampleRate: CAPTURE_SAMPLE_RATE,
    });
  } catch (err) {
    logError(`AudioContext error: ${err.message}`);
    micStream.getTracks().forEach((t) => t.stop());
    micStream = null;
    return;
  }

  const actualRate = audioCtx.sampleRate;
  if (actualRate !== CAPTURE_SAMPLE_RATE) {
    log(`Browser sample rate: ${actualRate} Hz — will resample to ${CAPTURE_SAMPLE_RATE} Hz`);
  }

  // --- 3. Wire source → ScriptProcessorNode ---
  sourceNode = audioCtx.createMediaStreamSource(micStream);

  // ScriptProcessorNode is deprecated but widely supported and needs no extra
  // worker file, making it ideal for this debug MVP.
  scriptNode = audioCtx.createScriptProcessor(SCRIPT_PROCESSOR_BUFFER, 1, 1);

  scriptNode.onaudioprocess = (event) => {
    if (!ws || ws.readyState !== WebSocket.OPEN) return;

    // Mono channel Float32 samples at audioCtx.sampleRate
    const float32 = event.inputBuffer.getChannelData(0);
    const pcm16 = resampleAndConvert(float32, actualRate, CAPTURE_SAMPLE_RATE);

    if (pcm16.byteLength > 0) {
      ws.send(pcm16);
      log(`Audio chunk sent (${pcm16.byteLength} bytes)`);
    }
  };

  sourceNode.connect(scriptNode);
  // Connect to destination to keep the AudioContext running (silent output)
  scriptNode.connect(audioCtx.destination);

  log("Recording started");
  setUIRecording();
}

function stopRecording() {
  const wasRecording = btnStop && !btnStop.disabled;

  if (scriptNode) {
    scriptNode.disconnect();
    scriptNode.onaudioprocess = null;
    scriptNode = null;
  }
  if (sourceNode) {
    sourceNode.disconnect();
    sourceNode = null;
  }
  if (micStream) {
    micStream.getTracks().forEach((t) => t.stop());
    micStream = null;
  }
  if (audioCtx) {
    audioCtx.close().catch(() => {});
    audioCtx = null;
  }
  resampleBuffer = [];
  resamplePhase  = 0.0;

  if (wasRecording) {
    log("Recording stopped");
    // Reset chunk counter for the next turn
    responseChunkCount = 0;

    if (ws && ws.readyState === WebSocket.OPEN) {
      // Deepgram only fires EndOfTurn (→ FINAL transcript) after eot_timeout_ms
      // (1 second) of silence. When the mic stops, no more audio is sent and
      // Deepgram never sees that silence — so the turn hangs indefinitely.
      //
      // Fix: send 1.5 seconds of all-zero PCM16 frames to explicitly feed
      // Deepgram the silence it needs to trigger end-of-utterance detection.
      sendSilentFlush();

      log("Waiting for assistant response… (do not disconnect yet)", "warn");
      transcriptEl.textContent = "Waiting for assistant response…";
    }
  }
  setUIIdle();
}

// ─── Silent Flush ─────────────────────────────────────────────────────────────

/**
 * Send 1.5 seconds of PCM16 silence over the WebSocket.
 *
 * Deepgram's end-of-utterance detection fires only after eot_timeout_ms (1s)
 * of silence in the audio stream. Without this, stopping the mic leaves
 * Deepgram waiting forever and no FINAL transcript is ever emitted.
 *
 * 1.5s × 16000 samples/s × 2 bytes/sample = 48000 bytes, sent in 3 chunks.
 */
function sendSilentFlush() {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;

  // 500ms of silence per chunk, 3 chunks = 1.5s total
  const CHUNK_SAMPLES = 8000; // 500ms at 16kHz
  const CHUNKS        = 3;
  const silence       = new ArrayBuffer(CHUNK_SAMPLES * 2); // all zeros

  for (let i = 0; i < CHUNKS; i++) {
    ws.send(silence);
  }
  log("Silence flush sent (1.5 s) to trigger Deepgram end-of-utterance");
}

// ─── Resampling + PCM16 Conversion ────────────────────────────────────────────


/**
 * Resample Float32 samples from `srcRate` to `dstRate` using linear
 * interpolation, then convert to a signed 16-bit PCM ArrayBuffer.
 *
 * @param {Float32Array} samples   - Input samples (mono)
 * @param {number}       srcRate   - Source sample rate (Hz)
 * @param {number}       dstRate   - Destination sample rate (Hz)
 * @returns {ArrayBuffer}
 */
function resampleAndConvert(samples, srcRate, dstRate) {
  // If rates match, skip resampling
  if (srcRate === dstRate) {
    return float32ToPCM16(samples);
  }

  const ratio = srcRate / dstRate; // > 1 means downsampling
  const outputLength = Math.floor(samples.length / ratio);
  const output = new Float32Array(outputLength);

  for (let i = 0; i < outputLength; i++) {
    const pos   = i * ratio;
    const index = Math.floor(pos);
    const frac  = pos - index;

    const s0 = samples[index]     ?? 0;
    const s1 = samples[index + 1] ?? s0;
    output[i] = s0 + frac * (s1 - s0);
  }

  return float32ToPCM16(output);
}

/**
 * Convert Float32 samples (range −1.0 … +1.0) to signed Int16 PCM.
 *
 * @param {Float32Array} samples
 * @returns {ArrayBuffer}
 */
function float32ToPCM16(samples) {
  const buffer = new ArrayBuffer(samples.length * 2);
  const view   = new DataView(buffer);
  for (let i = 0; i < samples.length; i++) {
    // Clamp to [-1, 1] then scale to Int16 range
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    const int16   = clamped < 0
      ? Math.round(clamped * 0x8000)
      : Math.round(clamped * 0x7fff);
    view.setInt16(i * 2, int16, true /* little-endian */);
  }
  return buffer;
}

// ─── PCM16 Playback ───────────────────────────────────────────────────────────

/**
 * Decode a raw PCM16 ArrayBuffer and schedule it for immediate playback on a
 * shared AudioContext.  Chunks are played back-to-back in order.
 *
 * @param {ArrayBuffer} arrayBuffer - Raw PCM16, PLAYBACK_SAMPLE_RATE Hz, Mono
 */
function playPCM16Chunk(arrayBuffer, sampleRate) {
  // Create a playback AudioContext lazily (separate from the capture context)
  if (!window._playbackCtx || window._playbackCtx.state === "closed") {
    window._playbackCtx = new (window.AudioContext || window.webkitAudioContext)();
    nextPlaybackTime = 0;
    log("Playback context created");
  }

  const ctx = window._playbackCtx;

  try {
    // Convert Int16 little-endian → Float32
    const view        = new DataView(arrayBuffer);
    const sampleCount = arrayBuffer.byteLength / 2;
    const float32     = new Float32Array(sampleCount);

    for (let i = 0; i < sampleCount; i++) {
      const int16 = view.getInt16(i * 2, true /* little-endian */);
      float32[i]  = int16 / (int16 < 0 ? 0x8000 : 0x7fff);
    }

    // Use the sample rate advertised by the server in the turn_start frame.
    // Sarvam TTS defaults to 16000 Hz; using the wrong rate causes pitch/speed distortion.
    const audioBuf = ctx.createBuffer(1, sampleCount, sampleRate);
    audioBuf.copyToChannel(float32, 0);

    const source = ctx.createBufferSource();
    source.buffer = audioBuf;
    source.connect(ctx.destination);

    // Schedule playback; if we're behind, start immediately
    const startAt = Math.max(ctx.currentTime, nextPlaybackTime);
    source.start(startAt);
    nextPlaybackTime = startAt + audioBuf.duration;

    source.addEventListener("ended", () => {
      // Only log "Playback finished" when the queue is drained
      if (Math.abs(ctx.currentTime - nextPlaybackTime) < 0.05) {
        log("Playback finished");
        transcriptEl.textContent += " — Ready for next turn.";
      }
    });

    // Log "Playback started" only on the first chunk of a new response
    if (startAt <= ctx.currentTime + 0.01) {
      log("Playback started");
    }
  } catch (err) {
    logError(`Playback failed: ${err.message}`);
  }
}

// ─── Patient Data Summary Renderer ────────────────────────────────────────────

/**
 * Render the MedicalState dict sent in the session_summary frame.
 *
 * @param {Object} data - medical_state dict from the backend
 */
function renderSummary(data) {
  if (!data) return;

  const rows = [];

  function addRow(label, value) {
    if (value === null || value === undefined || value === "" || value === "UNKNOWN") return;
    rows.push(`<tr><th>${label}</th><td>${value}</td></tr>`);
  }

  // Patient Info
  const pi = data.patient_info || {};
  addRow("Name",        pi.name);
  addRow("Age",         pi.age !== null && pi.age !== undefined ? `${pi.age} years` : null);
  addRow("Gender",      pi.gender);
  addRow("Date of Birth", pi.date_of_birth);

  // Chief Complaint
  const cc = data.chief_complaint || {};
  addRow("Chief Complaint", cc.complaint);
  addRow("Complaint Duration", cc.duration);
  addRow("Complaint Severity", cc.severity);

  // Symptoms
  const symptoms = (data.symptoms || []).filter(s => s.present !== false);
  if (symptoms.length) {
    addRow("Symptoms", symptoms.map(s =>
      `${s.name}${s.severity ? ` (${s.severity})` : ""}${s.duration ? `, ${s.duration}` : ""}`
    ).join("; "));
  }

  // Past History
  const history = data.past_history || [];
  if (history.length) {
    addRow("Past History", history.map(h =>
      `${h.condition}${h.status ? ` (${h.status})` : ""}`
    ).join("; "));
  }

  // Medications
  const meds = data.medications || [];
  if (meds.length) {
    addRow("Medications", meds.map(m =>
      `${m.name}${m.dosage ? ` ${m.dosage}` : ""}${m.frequency ? `, ${m.frequency}` : ""}`
    ).join("; "));
  }

  // Allergies
  const allergies = data.allergies || [];
  if (allergies.length) {
    addRow("Allergies", allergies.map(a =>
      `${a.allergen}${a.reaction ? ` → ${a.reaction}` : ""}`
    ).join("; "));
  }

  // Lifestyle
  const ls = data.lifestyle || {};
  if (ls.occupation) addRow("Occupation", ls.occupation);
  if (ls.smoking !== null && ls.smoking !== undefined) addRow("Smoking",  ls.smoking ? "Yes" : "No");
  if (ls.alcohol  !== null && ls.alcohol  !== undefined) addRow("Alcohol", ls.alcohol  ? "Yes" : "No");

  if (rows.length === 0) {
    summaryEl.innerHTML = "<p>No patient data was collected.</p>";
  } else {
    summaryEl.innerHTML = `
      <table class="summary-table">
        <tbody>${rows.join("")}</tbody>
      </table>`;
  }

  summarySec.style.display = "block";
  summarySec.scrollIntoView({ behavior: "smooth" });
  log("Patient summary displayed");
}

// ─── Button Handlers ──────────────────────────────────────────────────────────

btnConnect.addEventListener("click", connect);
btnDisconnect.addEventListener("click", disconnect);
btnStart.addEventListener("click", startRecording);
btnStop.addEventListener("click", stopRecording);

// ─── Browser Compatibility Check ──────────────────────────────────────────────

(function checkBrowserCompatibility() {
  const issues = [];

  if (!window.WebSocket) {
    issues.push("WebSocket is not supported in this browser.");
  }
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    issues.push("getUserMedia is not supported in this browser. Use Chrome or Firefox over HTTPS.");
  }
  if (!window.AudioContext && !window.webkitAudioContext) {
    issues.push("Web Audio API is not supported in this browser.");
  }

  if (issues.length > 0) {
    issues.forEach(logError);
    btnConnect.disabled = true;
    setStatus("Browser Not Supported", "error");
  } else {
    log("Browser compatibility OK");
    setStatus("Disconnected", "disconnected");
    setUIDisconnected();
  }
})();
