# VoiceSplit AI

**Record once. Share responsibly.**

Prepare separate versions of one recording for your team, a customer and the public. Describe what to hide in plain language, listen to the suggested edits and download a separate WAV for each audience.

Built for the **Sarvam Year-End Hackathon 2026** · Open Initiative · Team lead **Lingadevaru H P** · [Problem statement](docs/VoiceSplit_AI_Problem_Statement.md)

> **Validation status**
> Local FFmpeg tests, API validation, frontend build and browser playback checks passed. Live Sarvam calls, Kannada-English listening checks, deployment and the demo recording are pending. Always review exports yourself. Speech recognition and privacy classifiers can miss sensitive material.

## Run locally

Use Python 3.12, Node.js 22 or 24, npm, FFmpeg and ffprobe. On Ubuntu, install the audio tools with `sudo apt install ffmpeg`. The following commands use Bash.

```bash
git clone https://github.com/Darshan2551/voicesplit-ai.git
cd voicesplit-ai/backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Set `SARVAM_API_KEY` in **backend/.env** using a key from the [Sarvam dashboard](https://dashboard.sarvam.ai/). Keep it on the server. No credentials or private audio belong in Git. Without a key you can still try local playback and the policy table.

### 1. Check real speech timing

Use a short, consented Kannada-English recording with several sentences, pauses and a language switch. Avoid real personal details during testing. The command sends audio to Saaras and consumes credits.

```bash
python check_timing.py /absolute/path/to/clip.wav
```

Open `backend/audit/index.html` locally. For every phrase, compare the exact cut with the clip that includes 400 ms of context on either side. Listen for clipped syllables, missing names or digits, extra words and errors at language switches. Compare with the original for omitted speech. Check every untranscribed interval. Checkboxes are temporary listening aids. Delete the private audit folder afterwards. The tool checks sample counts automatically. Only a listener can confirm speech alignment.

### 2. Start the API

From the same backend terminal, run the following command.

```bash
python -m uvicorn voicesplit.api:app --host 127.0.0.1 --port 8000 --no-access-log
```

### 3. Start the studio

In a second terminal, from the repository root, run the following commands.

```bash
cd frontend
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). The API defaults to [localhost:8000](http://localhost:8000/docs). Restart the backend after changing its environment.

## Try the workflow

1. Select a WAV, MP3 or M4A containing one audio track, up to 64 MiB and 15 minutes long. Play it locally before sending it to the server.
2. Enter an instruction such as *Hide all personal numbers, and remove pricing and salary discussions from the customer version.*
3. Choose **Cut**, **Mute** or **Tone**. Open **Audience rules** to rename, select or deselect audiences. Toggle a category to change its policy.
4. Select **Analyze recording**. Listen to the original, switch audience tabs and use the timestamp buttons to audition each phrase. Coral highlights show edits. Update the explanation or any decision before exporting.
5. Select **Build & verify**. Compare each output with the source, inspect its warnings and download each WAV separately. Changing a decision clears the previous downloads. Rebuild to apply it.
6. Use **Delete session** when finished. Remove private downloaded copies separately.

## Policy choices

| Category | Internal Team | Customer | Public |
| --- | --- | --- | --- |
| Personal contact | Remove | Remove | Remove |
| Salary, financial, strategy | Keep | Remove | Remove |
| Deadline, customer requirement, other | Keep | Keep | Remove |
| Explicit public information | Keep | Keep | Keep |

The brief's written internal policy and its example disagree on salaries. This implementation uses the written policy in §5.2. Toggle **Salary → Internal Team** to match the example. The customer financial rule covers all financial discussion, including margins. Explicitly public deadlines and announcements can be classified as public information.

The model can propose additional redactions based on your instruction. The server enforces every removal in the policy table. Explicit manual overrides win, even when they expose protected speech. A fresh analysis replaces manual decisions. When retrying only unresolved phrases, the studio preserves your edits to resolved phrases. Keep the original and review each export before sending it anywhere.

### When a phrase needs manual review

The studio checks up to eight phrases at a time. It matches replies by the original IDs, keeps valid decisions, and retries only missing, duplicated or invalid decisions once. If a reply is unreadable, all phrases in that request are retried. A retry can use additional credits.

If any phrases remain unresolved, the studio applies your selected redaction mode to them for every audience. Use **Next review** to inspect flagged phrases. Choose **Keep** only after listening. An export that keeps unclassified speech carries a warning even if the automated check finds no matches.

**Retry unresolved phrases** requests only outstanding decisions while the session, audience rules and instruction stay the same. It replaces manual changes on those outstanding phrases. API, quota or connectivity failures still surface as errors. Retrying the same plan after an interruption reuses validated results in that session. Validation warnings in server logs contain counts, provider and issue types. They exclude raw replies, instructions and transcripts.

## How it works

- **Audio** — FFmpeg decodes speech to 48 kHz mono 16-bit PCM. The player and editor use the same sample clock. Edits use sample-based trim and concat. Kept samples match the normalized source. Muting and the 880 Hz tone preserve duration. A completely cut file becomes one second of silence so it stays playable.
- **Transcription** — [Saaras v4](https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/how-to/word-level-timestamps) runs in code-mixed mode with automatic language detection and word timing. NumPy finds low-energy boundaries for REST requests under 30 seconds. Each part is resampled to 16 kHz for recognition. Chunk boundaries can split speech. Check them carefully.
- **Timing** — Invalid, missing or overlapping word timestamps stop processing. Pauses, punctuation and a seven-second target group words into phrases. Short gaps are split between neighbours. Gaps of two seconds or more appear as separate proposed redactions for review.
- **Decisions** — The configured provider ([Sarvam 105B](https://docs.sarvam.ai/api/token-factory/chat-completions) or Gemini) receives a JSON schema with the expected phrase and audience counts. The backend checks the IDs, decision counts, categories and reasons. The model cannot change timestamps.
- **Verification** — Exported audio goes through Saaras again. The server looks for normalized copies of removed phrases and numbers, including Indian-script digits, and asks Sarvam 105B to assess possible leaks. Unclear, silent or failed checks trigger manual review. Downloads remain available with those warnings. A lack of matches is no guarantee of privacy.
- **Interface** — Next.js, TypeScript, Tailwind CSS, Framer Motion and WaveSurfer.js. The browser polls FastAPI for stage progress. Original and edited audio can be played in turn.

## Privacy, cost and limitations

Only process recordings you have permission to send to the configured provider. Setting `GEMINI_API_KEY` selects Gemini for transcription, decisions and verification, even when both keys are present. Leave it empty for Sarvam. Audio, transcript text, instructions and rules leave the local environment during analysis and verification. Deleting a session clears the application's working copies and in-memory caches. It cannot remove downloaded files or control the provider's retention.

Session access uses a random bearer token held in the page. Refreshing loses access. Idle sessions expire after 30 minutes, checked once per minute. Files live in private temporary directories. Graceful shutdown cleans them up. A hard crash can leave temporary files on disk. Use ephemeral storage and a single API worker. The API limits concurrent sessions to six and is intended for a small controlled demo.

Original and verification transcripts have separate session caches. Identical audio chunks reuse previous results within the relevant cache. Repeated analysis and semantic verification still use model credits. Start with a short clip. No instant translation, voice cloning or generated replacement speech is included.

## Tests

From an activated backend environment, run the local suite.

```bash
python -m unittest discover -s tests -v
```

The offline tests use deterministic audio signals and real FFmpeg operations. They check exact samples, three audience exports, overrides, input formats, long recordings, missing timing, invalid policies, Unicode matching and session deletion. Separate protocol tests use isolated test responses to check partial failures, retries and private logging. They never make paid API calls.

To exercise the full API, use a short, consented recording **after** the listening check. This opt-in test calls the configured provider, builds three files, changes a decision, rebuilds and checks for verification errors. It consumes credits and deletes its session. Review the actual speech separately in the studio.

```bash
VOICESPLIT_TEST_AUDIO=/absolute/path/to/clip.wav python -m unittest discover -s tests -p test_live.py -v
```

From `frontend`, run `npm run typecheck` and `npm run build`.

## Deployment notes

The [Render blueprint](render.yaml) uses the backend Dockerfile and one Uvicorn worker. Supply the server-only Sarvam key and set `FRONTEND_ORIGIN` to the exact HTTPS origin of the frontend. The blueprint generates a private `STUDIO_KEY` to limit use of your credits. Enter that access key in the studio, never the Sarvam key.

For Vercel, choose `frontend` as the root directory, use the Next.js preset and set `NEXT_PUBLIC_API_URL` to the Render service URL without a trailing slash. Rebuild after changing the public API URL. Verify the browser origin matches the backend configuration. Keep the service restricted to trusted participants until you have completed the live checks and added deployment-level upload limits and rate limits.
