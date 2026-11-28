# Four-workflow migration (draft)

HS / ES are copied from V1; HL / EL from daily documentary. Existing files untouched. Manual only, read-only channel verification by default, no YouTube upload or public posting. Preview mode currently uses legacy bilingual generation internally but attaches only its selected language. True single-language production, language-specific Drive delivery, idempotent upload, editorial approval and schedules are not implemented yet. Shorts preview still reserves a plan in the language-specific Drive folder. Keep those folders separate from the legacy delivery root. Do not remove legacy credentials yet.

For each HINDI and ENGLISH suffix: GitHub secrets YT_CLIENT_ID_, YT_CLIENT_SECRET_, YT_REFRESH_TOKEN_, YT_CHANNEL_ID_, GOOGLE_CLIENT_ID_, GOOGLE_CLIENT_SECRET_, GOOGLE_DRIVE_REFRESH_TOKEN_, GEMINI_API_KEY_ (Shorts); variable GOOGLE_DRIVE_FOLDER_ID_. Shared provider credentials unchanged. No secrets stored in files.
