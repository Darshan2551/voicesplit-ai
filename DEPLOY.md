# Deploy for free

Two pieces: the studio (Next.js) as a Cloudflare Worker with static assets, and the API (FastAPI + FFmpeg) as a Render free web service.

## 1. API on Render

1. On [Render](https://render.com), choose **New → Blueprint** and pick this repository. Render reads `render.yaml` (free plan, Docker build from `backend/`).
2. Enter `GEMINI_API_KEY` for a testing run, or a `SARVAM_API_KEY` from the [Sarvam dashboard](https://dashboard.sarvam.ai/) for production. Leave `FRONTEND_ORIGIN` as the deployed studio URL. When both are set, Gemini is used; clear `GEMINI_API_KEY` to switch to Sarvam.
3. Deploy, then copy the service URL (for example `https://voicesplit-api.onrender.com`).
4. Copy the generated `STUDIO_KEY` from the service's Environment tab — visitors enter it in the studio's access-key field.

The free instance sleeps after 15 minutes idle, so the first request after a pause takes about a minute. Sessions live in memory, so a sleeping instance drops unfinished sessions.

## 2. Studio on Cloudflare Workers

```bash
cd frontend
npm ci
NEXT_PUBLIC_API_URL=https://<your-service>.onrender.com npm run build
npx wrangler deploy
```

`wrangler.jsonc` uploads `out/` as static assets with single-page fallback. Set `NEXT_PUBLIC_API_URL` at build time — it is baked into the bundle.

## Providers

`GEMINI_API_KEY` switches transcription and classification to Gemini (`gemini-2.5-flash`, word timings requested in the response schema). Word timings from Gemini are approximate, so listen to every export. Without it the app uses Sarvam Saaras and Sarvam 105B as before.
