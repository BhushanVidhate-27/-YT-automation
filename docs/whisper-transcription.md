# Transcribe authorized media with whisper.cpp

Open **Actions → Transcribe audio with Whisper → Run workflow** on main.
Supply the run ID and numeric artifact ID for an existing artifact in this
repository. Find the IDs in the run and artifact links. Set the spoken language
or choose auto. If the artifact has more than one supported media file, provide
the exact relative path of the file you want. Use media you are allowed to
transcribe, not a YouTube link.

Download the **whisper-transcript** artifact: it contains plain-text narration
and an SRT with cue times. This workflow uses the first audio stream, has a
300 MiB cap on the archive and selected file, and retains transcripts for
7 days. Anyone authorized to read this repository's Actions artifacts can read
the output; choose inputs accordingly.

Start with multilingual `base`; try `small` when accuracy matters more than
speed. Decoding runs on the Ubuntu CPU: no speech API key, no external upload
of source audio, but GitHub Actions minutes apply. The job stops after 45 minutes.
For very long inputs, split the audio if the job hits that limit. No production
workflows or publishing settings are changed.
