# DemenCare — local hackathon starter
Gentle reminders. Trusted connection.

**Fictional demonstration only.** Do not enter real patient data, use this to manage medication, deploy it publicly, or depend on it for care. This is a single-profile, localhost prototype. It does not connect to a real ESP32, Agora agent or RTC call. It is not an emergency service or medical device.

## Windows / VS Code
Extract the archive, open the folder in VS Code, and double-click `START_DemenCare.bat` (requires Python 3.11+). It installs dependencies into a virtual environment and starts the local server. No Git or GitHub is required. Keep the server window open. Alternatively, use the commands below.

Extract the ZIP into a new folder. Open that folder in VS Code (File > Open Folder), then open its PowerShell terminal. From the folder containing `app.py`:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ for the caregiver portal, choose **Open demo** (or Enter key and use `demo-caregiver`, the local demo default). Go to Device, generate a pairing code, open the simulator and enter the code. The code expires in 5 minutes and is single use. Create a meal or fictional medication reminder for a minute or two ahead in Malaysia time; for medication, explicitly tick the schedule-verification checkbox. Keep the server and simulator running. The caregiver portal can be closed: the server creates a due event at the scheduled time independently of the portal. When the simulator is open and polling, it displays the due event automatically. Select Acknowledge or Remind me later. Reopen the caregiver portal to review the recorded event.

The demo uses the browser's speech synthesis where available (not Agora). Browsers may restrict audio autoplay. The visual card is always shown; the simulator does not yet implement the distinct sound-only combinations or native offline reminders. Pairing and reminder delivery require the local server. The server marks displayed reminders with no response after five minutes, and undelivered due events after 15 minutes. It does not backfill old reminders after an extended outage. This is illustrative logic, not a validated medication workflow.

Personal Memory: select the daughter-visit question (current fictional record until local midnight when seeded) or appointment question (unknown). Use the portal Memory tab to add, edit or delete fictional records, approve them and set a Malaysia-time validity deadline. In the simulator, type the matching topic to retrieve the record. Backend has confirmed/stale/unavailable/conflicting classification. It is a deterministic lookup, not an LLM. No real call is placed; the simulator states that calling is unavailable.

## Test
```powershell
.\.venv\Scripts\python.exe -m pip install httpx
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
The test runs against a temporary database. To reset fictional data, stop the server and delete `demencare.sqlite3` only if you no longer need your local demo records.

## Design
See `docs/ARCHITECTURE.md`. Keep the local-only demo key and simulator tokens out of production; production requires proper identity, hashed/revocable device credentials, rate limits, HTTPS, profile authorization, consent and independent clinical/usability review.

## Verification
The automated backend test passed in the build environment, including personal fact creation, approval changes and deletion. Browser end-to-end testing was blocked by the environment browser policy; visual rendering and Windows launcher execution remain unverified.
