"""Read a manual Action envelope by environment; never echo submitted payloads."""
import contextlib
import io
import os
from pathlib import Path
import sys

import shorts_feedback

MAX_PAYLOAD_BYTES = 16384
MODES = {"recommend", "evaluate", "record"}
DEFAULT_LEDGER = Path(__file__).resolve().parent / "feedback" / "shorts" / "ledger.json"


def review(mode, payload, *, stdout=None, ledger=DEFAULT_LEDGER):
    if mode not in MODES:
        raise ValueError("Invalid offline feedback mode.")
    if not isinstance(payload, str) or not payload.strip():
        raise ValueError("A JSON envelope is required for this mode.")
    if len(payload.encode("utf-8")) > MAX_PAYLOAD_BYTES:
        raise ValueError("The JSON envelope exceeds the 16 KiB limit.")
    # Validate shape and decide whether to supply the default ledger without printing
    # JSON parsing errors, which might disclose part of a manually submitted payload.
    import json
    try:
        envelope = json.loads(payload)
    except (ValueError, RecursionError):
        raise ValueError("The offline feedback envelope is invalid JSON.") from None
    if not isinstance(envelope, dict):
        raise ValueError("The offline feedback envelope must be a JSON object.")
    argv = [mode]
    if mode in {"recommend", "record"} and "ledger" not in envelope:
        argv.extend(("--ledger", str(ledger)))
    plain_output = io.StringIO()
    with contextlib.redirect_stderr(io.StringIO()):
        try:
            shorts_feedback.main(argv, stdin=io.StringIO(payload), stdout=plain_output)
        except (SystemExit, RecursionError):
            raise ValueError("Invalid feedback envelope for this mode. Check the example schema.") from None
    (stdout if stdout is not None else sys.stdout).write(plain_output.getvalue())


if __name__ == "__main__":
    try:
        review(os.getenv("FEEDBACK_MODE", ""), os.getenv("FEEDBACK_PAYLOAD", ""))
    except (ValueError, UnicodeError) as exc:
        raise SystemExit(str(exc)) from None
