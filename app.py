import html
import json
import os
import tempfile
from email.parser import BytesParser
from email.policy import default as email_policy
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from transcribe import load_dotenv

HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))

HTML_PAGE = """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Sarvam Speech-to-Text</title>
  <style>
    :root { color-scheme: light dark; font-family: system-ui, -apple-system, sans-serif; }
    body { max-width: 680px; margin: 2rem auto; padding: 0 1.25rem; line-height: 1.5; }
    .topbar { display: flex; justify-content: space-between; align-items: center; gap: 0.75rem; flex-wrap: wrap; padding: 0.65rem 1rem; margin-bottom: 1.5rem; border: 1px solid rgba(128,128,128,0.3); border-radius: 8px; font-size: 0.88rem; }
    .badge { display: inline-flex; align-items: center; gap: 0.4rem; font-weight: 600; }
    .dot { width: 8px; height: 8px; border-radius: 50%; background: #16a34a; display: inline-block; }
    .dot.exhausted { background: #dc2626; }
    .topbar a { color: #3b82f6; text-decoration: none; font-weight: 500; }
    .topbar a:hover { text-decoration: underline; }
    h1 { font-size: 1.5rem; margin-bottom: 0.25rem; }
    p.sub { color: gray; margin-top: 0; margin-bottom: 1.5rem; font-size: 0.95rem; }
    form { display: grid; gap: 1rem; padding: 1.25rem; border: 1px solid rgba(128,128,128,0.3); border-radius: 10px; }
    label { display: grid; gap: 0.35rem; font-weight: 600; font-size: 0.9rem; }
    .row { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
    input[type="file"], select, button { font: inherit; padding: 0.55rem 0.75rem; border-radius: 6px; border: 1px solid rgba(128,128,128,0.4); }
    button { cursor: pointer; font-weight: 600; background: #2563eb; color: #fff; border: none; padding: 0.7rem 1rem; }
    button:disabled { opacity: 0.6; cursor: wait; }
    .result { margin-top: 1.5rem; padding: 1.25rem; border: 1px solid rgba(128,128,128,0.3); border-radius: 10px; display: none; }
    .result.visible { display: block; }
    .meta { font-size: 0.85rem; color: gray; margin-bottom: 0.5rem; display: flex; justify-content: space-between; align-items: center; }
    pre { white-space: pre-wrap; word-wrap: break-word; margin: 0; font-family: inherit; font-size: 1rem; }
    .error { color: #dc2626; font-weight: 600; }
    .copy-btn { background: transparent; color: inherit; border: 1px solid rgba(128,128,128,0.4); padding: 0.25rem 0.6rem; font-size: 0.8rem; }
  </style>
</head>
<body>
  <div class="topbar">
    <span class="badge">
      <span class="dot" id="creditDot"></span>
      <span id="creditStatus">Credits: Active (exact balance in dashboard)</span>
    </span>
    <a href="https://dashboard.sarvam.ai" target="_blank" rel="noopener noreferrer">Check Credits in Sarvam Dashboard &rarr;</a>
  </div>
  <h1>Sarvam Speech-to-Text</h1>
  <p class="sub">Upload an audio file (WAV, MP3, M4A, OGG, FLAC, WebM) to transcribe locally via Sarvam AI.</p>

  <form id="uploadForm">
    <label>
      Audio file
      <input type="file" id="audioFile" name="file" accept="audio/*,.wav,.mp3,.m4a,.ogg,.flac,.webm,.aac" required />
    </label>
    <div class="row">
      <label>
        Mode
        <select name="mode" id="mode">
          <option value="transcribe" selected>Transcribe (original language)</option>
          <option value="translate">Translate (to English)</option>
          <option value="codemix">Codemix (e.g. Hinglish)</option>
          <option value="verbatim">Verbatim</option>
          <option value="translit">Transliterate (Latin script)</option>
        </select>
      </label>
      <label>
        Language
        <select name="language_code" id="language_code">
          <option value="unknown" selected>Auto-detect</option>
          <option value="en-IN">English (en-IN)</option>
          <option value="hi-IN">Hindi (hi-IN)</option>
          <option value="bn-IN">Bengali (bn-IN)</option>
          <option value="ta-IN">Tamil (ta-IN)</option>
          <option value="te-IN">Telugu (te-IN)</option>
          <option value="kn-IN">Kannada (kn-IN)</option>
          <option value="ml-IN">Malayalam (ml-IN)</option>
          <option value="mr-IN">Marathi (mr-IN)</option>
          <option value="gu-IN">Gujarati (gu-IN)</option>
          <option value="pa-IN">Punjabi (pa-IN)</option>
          <option value="od-IN">Odia (od-IN)</option>
        </select>
      </label>
    </div>
    <button type="submit" id="submitBtn">Transcribe Audio</button>
  </form>

  <div class="result" id="resultBox">
    <div class="meta">
      <span id="metaText"></span>
      <button type="button" class="copy-btn" id="copyBtn">Copy</button>
    </div>
    <pre id="transcriptText"></pre>
  </div>

  <script>
    const form = document.getElementById("uploadForm");
    const submitBtn = document.getElementById("submitBtn");
    const resultBox = document.getElementById("resultBox");
    const metaText = document.getElementById("metaText");
    const transcriptText = document.getElementById("transcriptText");
    const copyBtn = document.getElementById("copyBtn");

    form.addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileInput = document.getElementById("audioFile");
      if (!fileInput.files.length) return;

      submitBtn.disabled = true;
      submitBtn.textContent = "Transcribing... (long audio uses batch API)";
      resultBox.classList.remove("visible");
      transcriptText.classList.remove("error");

      try {
        const data = new FormData(form);
        const res = await fetch("/transcribe", { method: "POST", body: data });
        const payload = await res.json();
        if (!res.ok) {
          if (res.status === 402 || payload.code === "insufficient_quota_error") {
            document.getElementById("creditDot").classList.add("exhausted");
            document.getElementById("creditStatus").textContent = "Credits: Exhausted (402) — Top up required";
          }
          throw new Error(payload.error || "Transcription failed");
        }

        const lang = payload.language_code ? `Detected: ${payload.language_code}` : "Done";
        metaText.textContent = `${lang} | Request: ${payload.request_id || "-"}`;
        transcriptText.textContent = payload.transcript || "(empty transcript)";
        copyBtn.style.display = payload.transcript ? "inline-block" : "none";
      } catch (err) {
        metaText.textContent = "Error";
        transcriptText.textContent = err.message;
        transcriptText.classList.add("error");
        copyBtn.style.display = "none";
      } finally {
        resultBox.classList.add("visible");
        submitBtn.disabled = false;
        submitBtn.textContent = "Transcribe Audio";
      }
    });

    copyBtn.addEventListener("click", async () => {
      await navigator.clipboard.writeText(transcriptText.textContent);
      copyBtn.textContent = "Copied!";
      setTimeout(() => (copyBtn.textContent = "Copy"), 1500);
    });
  </script>
</body>
</html>
"""


def parse_multipart(content_type: str, body: bytes) -> dict[str, tuple[str | None, str | None, bytes]]:
    """Parse multipart/form-data using Python's stdlib email parser."""
    header = f"Content-Type: {content_type}\r\nMIME-Version: 1.0\r\n\r\n".encode("utf-8")
    msg = BytesParser(policy=email_policy).parsebytes(header + body)
    fields: dict[str, tuple[str | None, str | None, bytes]] = {}
    for part in msg.iter_parts():
        name = part.get_param("name", header="content-disposition")
        if not name:
            continue
        filename = part.get_filename()
        payload = part.get_payload(decode=True) or b""
        fields[name] = (filename, part.get_content_type(), payload)
    return fields


def transcribe_batch(
    client: SarvamAI,
    filename: str,
    file_bytes: bytes,
    mode: str,
    language_code: str,
) -> dict:
    """Transcribe audio longer than 30 seconds using Sarvam's batch STT job API."""
    safe_name = os.path.basename(filename or "audio.wav")
    with tempfile.TemporaryDirectory() as tmpdir:
        input_path = os.path.join(tmpdir, safe_name)
        out_dir = os.path.join(tmpdir, "out")
        with open(input_path, "wb") as f:
            f.write(file_bytes)

        job = client.speech_to_text_job.create_job(
            model="saaras:v3",
            mode=mode,
            language_code=language_code,
        )
        job.upload_files([input_path])
        job.start()
        status = job.wait_until_complete(poll_interval=2, timeout=600)
        if status.job_state.lower() != "completed":
            results = job.get_file_results()
            failed = results.get("failed") or []
            err_msg = failed[0].get("error_message") if failed else None
            raise RuntimeError(err_msg or f"Batch job ended with state: {status.job_state}")

        job.download_outputs(out_dir)
        output_path = os.path.join(out_dir, f"{safe_name}.json")
        with open(output_path, "r", encoding="utf-8") as f:
            data = json.load(f)

    return {
        "request_id": data.get("request_id") or job.job_id,
        "transcript": data.get("transcript", ""),
        "language_code": data.get("language_code"),
    }


class TranscribeHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        if self.path == "/health":
            self._send_json(HTTPStatus.OK, {"status": "ok"})
            return
        if self.path != "/":
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        raw = HTML_PAGE.encode("utf-8")
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self) -> None:
        if self.path != "/transcribe":
            self.send_error(HTTPStatus.NOT_FOUND)
            return

        content_type = self.headers.get("Content-Type", "")
        content_length = int(self.headers.get("Content-Length", "0"))
        if not content_type.startswith("multipart/form-data") or content_length <= 0:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Expected multipart/form-data upload."})
            return

        body = self.rfile.read(content_length)
        fields = parse_multipart(content_type, body)
        file_part = fields.get("file")
        if not file_part or not file_part[2]:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": "No audio file uploaded."})
            return

        filename, mime_type, file_bytes = file_part
        mode = (fields.get("mode", (None, None, b"transcribe"))[2]).decode("utf-8") or "transcribe"
        language_code = (fields.get("language_code", (None, None, b"unknown"))[2]).decode("utf-8") or "unknown"

        api_key = os.environ.get("SARVAM_API_KEY")
        if not api_key:
            self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": "SARVAM_API_KEY is not configured."})
            return

        try:
            client = SarvamAI(api_subscription_key=api_key)
            try:
                response = client.speech_to_text.transcribe(
                    file=(filename or "audio.wav", file_bytes, mime_type or "application/octet-stream"),
                    model="saaras:v3",
                    mode=mode,
                    language_code=language_code,
                )
                result = {
                    "request_id": response.request_id,
                    "transcript": response.transcript,
                    "language_code": response.language_code,
                }
            except ApiError as api_err:
                if api_err.status_code == 400 and "30 seconds" in str(api_err.body):
                    result = transcribe_batch(
                        client,
                        filename or "audio.wav",
                        file_bytes,
                        mode,
                        language_code,
                    )
                else:
                    raise

            self._send_json(HTTPStatus.OK, result)
        except ApiError as api_err:
            if api_err.status_code == 402:
                self._send_json(
                    HTTPStatus.PAYMENT_REQUIRED,
                    {
                        "code": "insufficient_quota_error",
                        "error": "Sarvam API credits exhausted (402). Top up in the Sarvam Dashboard.",
                    },
                )
            else:
                self._send_json(HTTPStatus.BAD_GATEWAY, {"error": html.unescape(str(api_err))})
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_GATEWAY, {"error": html.unescape(str(exc))})

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    load_dotenv()
    if not os.environ.get("SARVAM_API_KEY"):
        raise SystemExit("SARVAM_API_KEY is not set.")
    server = ThreadingHTTPServer((HOST, PORT), TranscribeHandler)
    print(f"Sarvam STT app running at http://{HOST}:{PORT}")
    server.serve_forever()


if __name__ == "__main__":
    main()
