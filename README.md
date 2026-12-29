# VoiceSplit AI

**Record once. Share responsibly.**

Multilingual audio redaction for the Sarvam Year-End Hackathon, Open Initiative. See the [project brief](docs/VoiceSplit_AI_Problem_Statement.md).

## Check the timing first

With FFmpeg, ffprobe and Python 3.12 installed, enter `backend`, install `requirements.txt`, copy `.env.example` to `.env` and set SARVAM_API_KEY. Run `python check_timing.py path/to/recording.wav` on a consented Kannada-English recording. Open `audit/index.html` locally and compare the exact cuts with the context clips. Delete the private audit folder after checking. Listening validation is pending.
