# Sarvam Speech-to-Text App

Speech-to-text web app powered by Sarvam AI (`saaras:v3`).

## Deploy to Netlify (via Git)

1. Push this repository to GitHub/GitLab/Bitbucket (`.gitignore` already excludes `.env`).
2. In Netlify: **Add new site -> Import an existing project** and select your repo.
   - Netlify automatically reads `netlify.toml` (`publish = "public"`, `functions = "netlify/functions"`).
   - No build command is needed.
3. In Netlify **Site configuration -> Environment variables**, add:
   - `SARVAM_API_KEY` = your Sarvam AI API key
4. Deploy — Netlify gives you the live `https://<your-site>.netlify.app` link to share internally.

> **Netlify limits**: Standard Netlify Functions have a 10s timeout and 6 MB upload limit, which works for audio clips up to 30 seconds. For longer audio files (>30s), run the Python server (`python app.py`) locally or on Render/Railway (it automatically uses Sarvam's Batch API).

## Run Locally (Python server with >30s batch support)

```bash
pip install -r requirements.txt
cp .env.example .env   # add your SARVAM_API_KEY
python app.py
```

Open `http://127.0.0.1:8000`.
