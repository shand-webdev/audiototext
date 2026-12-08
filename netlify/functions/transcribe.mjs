const SARVAM_URL = "https://api.sarvam.ai/speech-to-text";

function jsonResponse(status, body) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8" },
  });
}

export default async (req) => {
  if (req.method !== "POST") {
    return jsonResponse(405, { error: "Method not allowed" });
  }

  const apiKey = process.env.SARVAM_API_KEY;
  if (!apiKey) {
    return jsonResponse(500, { error: "SARVAM_API_KEY is not configured." });
  }

  try {
    const incoming = await req.formData();
    const file = incoming.get("file");
    if (!file || typeof file === "string") {
      return jsonResponse(400, { error: "No audio file uploaded." });
    }

    const mode = incoming.get("mode") || "transcribe";
    const languageCode = incoming.get("language_code") || "unknown";

    const outbound = new FormData();
    outbound.append("file", file, file.name || "audio.wav");
    outbound.append("model", "saaras:v3");
    outbound.append("mode", String(mode));
    outbound.append("language_code", String(languageCode));

    const upstream = await fetch(SARVAM_URL, {
      method: "POST",
      headers: { "api-subscription-key": apiKey },
      body: outbound,
    });

    const data = await upstream.json().catch(() => ({}));
    if (!upstream.ok) {
      if (upstream.status === 402) {
        return jsonResponse(402, {
          code: "insufficient_quota_error",
          error: "Sarvam API credits exhausted (402). Top up in the Sarvam Dashboard.",
        });
      }
      const message = data?.error?.message || data?.message || `Sarvam API error (${upstream.status})`;
      return jsonResponse(upstream.status, { error: message });
    }

    return jsonResponse(200, {
      request_id: data.request_id || null,
      transcript: data.transcript || "",
      language_code: data.language_code || null,
    });
  } catch (err) {
    return jsonResponse(502, { error: err?.message || "Transcription failed" });
  }
};
