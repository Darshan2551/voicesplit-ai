# VoiceSplit AI: Full Problem Statement

**Read this whole document before building anything.** It is written so that a human teammate or an AI coding agent can start work from it alone.

---

## 0. Instructions for AI agents

If you are an AI agent reading this:
- Treat this document as the single source of truth for the project.
- Build what is described in Sections 5 to 9. Do not add features from the "Out of scope" list.
- Never use dummy data, hardcoded AI responses, or simulated processing. Every feature must call real services and produce real output files.
- If a requirement is ambiguous, pick the simplest option that satisfies the stated goal and note the assumption in the README.
- Prioritise in the order given in Section 9.

---

## 1. Event context

| Item | Detail |
|---|---|
| Hackathon | Sarvam Year-End Hackathon 2026 |
| Organiser | Sarvam AI |
| Format | Fully online, 5 days |
| Dates | 12 AM IST, 25 Dec 2026 to 12 AM IST, 30 Dec 2026 |
| Team size | Solo, or a team of up to 4 including the registered lead |
| Credits | 1,000 Sarvam API credits per participant |
| Track | **Open Initiative** (open track, build your own idea using at least one Sarvam AI product) |
| Mandatory | Use at least one Sarvam AI product. Keep a public GitHub repo. |
| Winners | One winner per track, with a mystery reward. Announced after 30 Dec 2026 on Discord and by email. |
| Final submission | Separate from the leaderboard. Details are shared on Discord before 30 Dec 2026. The final submission names the team, the problem statement, and the track. |

Sarvam products available for this project: **Saaras** (speech recognition), **Sarvam 105B** (LLM), **Mayura** (translation), **Bulbul** (text-to-speech), **Document AI**, **Voice Agents**, **Sarvam Prism**, **Token Factory**, **Dictate**, **Content Studio**, **Cowork**.

Scoring signals on the leaderboard include: Sarvam products actually used in public code, commits on separate days, Indian language support, a live link, a demo video, a README, and social posts. Build something that is real, public, and demonstrable.

---

## 2. Project name and one-line summary

**VoiceSplit AI**: An intelligent, multilingual audio editing platform. A user uploads one recording, describes in plain language who the audience is, and receives edited audio files with sensitive parts removed, one version per audience.

Tagline: *Record once. Share responsibly.*

---

## 3. The problem

People record meetings, lectures, interviews, phone calls, and voice messages. These recordings mix useful content with confidential material, such as:
- Personal details, including phone numbers and addresses
- Salaries and compensation
- Financial figures, including profit margins and budgets
- Internal business strategy
- Private family or personal discussions

**Sharing these recordings exposes that confidential material.** The owner has two bad options:
1. Share the full recording and expose private information.
2. Manually cut the audio, which is slow, error-prone, and needs audio editing skill.

**The problem gets harder with Indian multilingual speech.** Conversations often switch between Kannada, Hindi, English, and other Indian languages within one sentence (code-mixing). Standard audio tools cannot find sensitive content in that speech, and general transcription tools do not understand the context well enough to decide what is sensitive.

**There is no simple way to produce several audience-specific versions from one source recording.** For example, one meeting may need:
- A full internal version for the team
- A customer version without salaries or margins
- A public version with only announced information

Today this means making several manual copies and editing each one by hand.

---

## 4. Who it is for

| User | Need |
|---|---|
| Startup founders and managers | Share meeting recordings with customers, investors, or partners without leaking internal data |
| Teachers and lecturers | Publish lecture recordings with student or personal information removed |
| Researchers and journalists | Share interview recordings with identifying details removed |
| Small business owners | Share call recordings or voice notes with suppliers or staff, safely |
| Anyone recording in Indian languages | Get the same privacy protection that English speakers get from text tools |

---

## 5. What the solution must do

The system takes **one audio file** and **one natural-language instruction**, then returns **one or more edited audio files**.

### 5.1 Core flow (end to end)

1. **Upload.** User uploads an audio file (common formats such as MP3, WAV, M4A).
2. **Transcribe.** The system transcribes the audio with word or segment timestamps. It supports Kannada, Hindi, and English, including code-mixed speech. Use Saaras.
3. **Detect.** An LLM (Sarvam 105B) reads the transcript with its timestamps and labels each segment with:
   - Category: personal contact, salary, financial, strategy, deadline, customer requirement, public information, or other
   - Sensitivity level
   - Reason for the label, in plain language
   - Start and end timestamps
4. **Instruct.** The user types or speaks an instruction, for example: *"Remove all financial discussions, hide personal phone numbers, and create a version I can share with customers."* The LLM converts this into a per-segment decision for each requested audience.
5. **Edit the real audio.** For each audience, the system builds an edited file:
   - Removed segments are cut out, or replaced with silence or a tone, as chosen by the user.
   - Non-sensitive speech is kept as the original audio. Do not regenerate speech with TTS for kept segments.
   - Use FFmpeg for the cutting and concatenation.
6. **Preview.** The user can play the original and each edited version, side by side, and see the flagged segments on a waveform (WaveSurfer.js).
7. **Correct.** The user can override any AI decision on any segment: keep, remove, or mute. Corrections are applied and the file is rebuilt.
8. **Verify.** After export, the system re-transcribes each edited file and scans it for remaining sensitive terms. Uncertain results are flagged for manual review. Do not claim the file is clean without this check.
9. **Download.** The user downloads each audience version as a separate audio file.

### 5.2 Audience model

Each audience is a named output with a policy. Default audiences:
- **Internal Team:** everything except personal contacts
- **Customer:** no salaries, no profit margins, no personal contacts, no internal strategy
- **Public:** only segments explicitly marked as public information

Users can rename audiences and change their rules. The policy table (segment category × audience, keep or remove) must be visible and editable in the UI.

### 5.3 Example

Input: a 10-minute founder meeting in Kannada and English that covers product launch plans, employee salaries, internal profit margins, customer requirements, personal phone numbers, and public deadlines.

Expected output:

| Information | Internal Team | Customer | Public |
|---|---|---|---|
| Product launch plans | Keep | Keep | Keep |
| Employee salaries | Remove | Remove | Remove |
| Profit margins | Keep | Remove | Remove |
| Customer requirements | Keep | Keep | Remove |
| Personal contacts | Remove | Remove | Remove |
| Public deadlines | Keep | Keep | Keep |

Three downloadable audio files are produced, one per audience.

---

## 6. Functional requirements

| ID | Requirement | Priority |
|---|---|---|
| F1 | Upload a single audio file and store it for processing | Must |
| F2 | Transcribe Kannada, Hindi, English, and code-mixed speech with timestamps (Saaras) | Must |
| F3 | Detect sensitive segments with category, reason, and timestamps (Sarvam 105B) | Must |
| F4 | Accept a natural-language instruction (text input required; voice input optional) | Must |
| F5 | Produce at least 3 audience-specific edited audio files from one source | Must |
| F6 | Cut and rebuild real audio with FFmpeg, keeping original audio for non-sensitive parts | Must |
| F7 | Waveform view showing flagged segments and allowing manual override | Must |
| F8 | Side-by-side playback of original and each edited version | Must |
| F9 | Re-transcribe exported audio and scan for leftover sensitive content | Must |
| F10 | Show AI reasoning per flagged segment, editable by the user | Should |
| F11 | Translate the transcript (Mayura) for a translated output | Could (stretch) |
| F12 | Regenerate speech for redacted parts or translated output (Bulbul) | Could (stretch) |
| F13 | Voice input for the natural-language instruction | Could (stretch) |

---

## 7. Non-functional requirements

- **Real processing only.** No mocked transcripts, fake detections, or simulated edits. Demo files must come from the pipeline.
- **Timestamp accuracy.** Every edit depends on accurate timestamps. Validate timestamps on a test file before building anything on top of them.
- **Privacy.** Uploaded audio is for processing only. Delete intermediate files when a session ends, or provide a delete action. Do not log raw transcripts of sensitive content to public places.
- **Language.** Transcripts and detection must work with code-mixed speech, not only pure Kannada or pure English.
- **Responsiveness.** Show progress for each pipeline stage (transcribe, detect, edit, verify). Do not block the whole UI.
- **Transparency.** Users must be able to see why each segment was flagged. The system must never silently remove content.
- **Cost awareness.** The hackathon gives 1,000 credits. Use the smallest suitable model for each step and cache transcripts so reprocessing does not re-bill.

---

## 8. Technology stack

| Layer | Choice |
|---|---|
| Frontend | Next.js, TypeScript, Tailwind CSS, Framer Motion |
| Waveform | WaveSurfer.js |
| Backend | Python, FastAPI |
| Audio processing | FFmpeg, NumPy |
| AI | Sarvam APIs: Saaras (speech-to-text), Sarvam 105B (LLM for detection and editing decisions), Mayura (translation, stretch), Bulbul (speech generation, stretch) |
| Deployment | Vercel (frontend), Render (backend) |
| Public repo | GitHub, public, with README |

---

## 9. Build priority for the hackathon

Work in this order. Do not start a later step until the earlier one works on real audio.

1. **Validate timestamp accuracy.** Transcribe a Kannada-English test clip with Saaras. Confirm that segment timestamps line up with the audio when cut with FFmpeg.
2. **Real audio editing and export.** Take one file, one set of sensitive segments, cut them, and export a playable file.
3. **Audience-specific outputs.** Use the audience policy table to generate three real files from one recording.
4. **Privacy re-check.** Re-transcribe exported files and flag leftover sensitive terms.
5. **Waveform UI and manual override.** Show segments and let users correct decisions.
6. **Demo polish and submission assets.** README, demo video, live link, public repo.

**Stretch (only after step 5 works):** Mayura translation, Bulbul voice regeneration, voice instruction input.

---

## 10. Out of scope

Do not build these unless the core in Section 9 is complete:
- Translation and speech regeneration (stretch items F11, F12)
- User accounts, payments, or multi-user collaboration
- Mobile apps
- Real-time or live-call redaction
- Video files
- Any feature that calls services other than Sarvam, FFmpeg, and the chosen hosting platforms

---

## 11. Demo script (two minutes)

1. Upload a Kannada-English conversation that contains confidential information.
2. The system transcribes it and highlights sensitive segments with reasons.
3. Select the Customer, Internal Team, and Public audiences.
4. Generate three different recordings.
5. Play the original and the Customer version side by side.
6. Run the privacy verification and show the result.
7. Download the edited recording.

---

## 12. Success criteria

The project is complete for the hackathon when all of the following are true on a real recording:
- [ ] Transcript timestamps match the audio within an acceptable margin, verified by listening
- [ ] Sensitive segments are detected with a reason for each
- [ ] At least three audience versions are produced as real, playable audio files
- [ ] Original speech is preserved in non-sensitive parts
- [ ] A user can override any decision and the file rebuilds
- [ ] Privacy re-check runs on exported files and reports leftover matches
- [ ] Project is live (Vercel and Render links), public on GitHub, with a README and a demo video
- [ ] Submission names the team, this problem statement, and the Open Initiative track

---

## 13. Team and project metadata

- Team lead: Lingadevaru H P
- Track: Open Initiative
- Problem statement: this document
- Repository: public GitHub, to be created
- Event: Sarvam Year-End Hackathon 2026
