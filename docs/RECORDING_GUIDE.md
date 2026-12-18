# Record the observatory

Install the dependencies from the root README. Use a free frontend and backend port. From the activated Python environment run `python scripts/demo.py --recording`. This builds locally, selects the loopback backend for the given ports, clears the child process Gemini key and starts Next in production mode. Keep credentials out of the environment and use the default offline planner. No Docker or remote font download is needed. Add `--check` to stop after HTTP readiness. For normal development use `make demo` or `python scripts/demo.py`.

Open http://127.0.0.1:3000 at 1920 × 1080. Close unrelated tabs and notifications. Confirm SYNTHETIC, API connected and the expected sample. Select Demo Mode. Use Next or Right, Back or Left, Exit or Escape. Keep focus outside editable controls for shortcuts. The speed selector changes the outage playback. Choose 1× for the [script](DEMO_SCRIPT.md). Reduced motion jumps to the final classification. Replay does not resubmit. Reset demo opens a fresh session. Mirror shows a controlled experiment and offline fallback. End at Reports.

If a record expires, choose New session and restart the tour. A new session loses the visible investigation. If the gateway reports throttling, allow its rolling minute to drain. Rehearse from a fresh process instead of running stress tests against a recording session. Keep the ports and allowed origins aligned. A 404 on session creation suggests the wrong API base, while a missing individual record may be unavailable to that session.

Local evidence is described in [browser verification](BROWSER_VERIFICATION.md). The automated video has no narration. Its mobile segment resizes the same browser. No public deployment is part of this procedure.
