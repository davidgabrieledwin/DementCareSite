# DemenCare architecture | MVP implementation and target design
Basis: latest DemenCare Project Summary v1 and caregiver portal HTML. Use DemenCare branding (the document retains legacy CareBridge headings). Scope: early and middle-stage dementia, individually configurable accessibility; no late-stage/clinical monitoring. Core modules: Personal Memory, Daily Guidance, Caregiver Connection.

## System topology
```mermaid
flowchart LR
 C[Mobile-first caregiver portal] -->|REST and local demo key| B[FastAPI backend]
 B --> D[(SQLite)]
 S[Server scheduler] --> D
 E[Browser device simulator] -->|Pair code, device token, polling| B
 B --> M[Memory validation]
 E -. future firmware .-> H[ESP32 Mosaico touch and audio]
 H -. future native audio or disclosed gateway .-> A[Agora Conversational AI]
 A -. restricted tools .-> B
 H -. future RTC .-> R[Agora RTC]
 R -. future voice call .-> C
```
Solid paths implemented in local starter; dotted paths are proposed and untested. The physical device is the intended primary patient UI; the caregiver portal is mobile-first using the supplied HTML/CSS baseline. Agora handles conversational audio and RTC, not the authoritative facts. No full LLM on ESP32. Native custom firmware is preferred only if touch and audio can coexist; retain standard firmware with a disclosed browser audio gateway otherwise. Verify board revision, backup/recovery and workshop constraints before flashing. Do not describe gateway audio as native hardware.

## Reminder flow
Caregiver creates/edits/pauses a schedule → API validates (including medication schedule confirmation) → SQLite persists → server scheduler independently creates unique due occurrences → paired simulator polls → renders and reports display → user acknowledges or postpones → event updates → caregiver views event history. No response is distinct from not delivered. Acknowledgement never proves ingestion or meal completion. Fixed demo postponement is five minutes, no-response window five minutes, delivery expiry 15 minutes. The backend clock is Malaysia time; recurrence supports daily, weekdays, weekends, dated once. Production requires selected-day recurrence, configurable snooze/expiry, device clock/NTP validation, cache versioning, offline event queue, stale schedule marking, sync timestamps and idempotent occurrence identifiers; local scheduling must eventually run on ESP32 or verified local service independently of caregiver browser and network. The demo server scheduler is not an offline device scheduler.

## Data model
- reminders: ID, title, category, time, timezone, recurrence, once date, prompt mode, enabled, prompt, medication verification, created_by, updated_at. JSON payload stored in SQLite.
- events: unique reminder ID + UTC occurrence, scheduled_at, triggered_at, response status, responded_at, snoozed_until, copied title/category/prompt/mode.
- facts: ID, topic, value, approval, source, updated_at, valid_until. Classify current approved matches as confirmed/conflicting; expired matches stale; missing unavailable. Exact topic matching in demo, not semantic retrieval. Production requires profile_id, provenance, approval roles, update audit, per-fact freshness and profile isolation.
- meta: local demo pairing code/expiry, device token, last seen. One fictional profile only; no production user accounts. In production, use hashed credentials, expiry/revocation, secure one-time pairing, roles and profile membership checks, TLS, audit logs, token rotation and rate limits.

## API (implemented)
GET /api/overview (caregiver); POST /api/reminders; PUT/DELETE /api/reminders/{id}; POST /api/pairing-code; POST /api/pair; GET /api/device/state; POST /api/device/events/{id}; GET /api/device/memory?topic=...; GET/POST /api/facts; PUT/DELETE /api/facts/{id} (caregiver only). OpenAPI at /docs.

## Agora integration contract (future)
1. Configure Agora project and agent using actual account/SDK version. Verify audio session before integration. Server stores credentials in environment, issues scoped short-lived tokens, never sends certificate to clients.
2. Voice question -> STT -> LLM intent -> backend scoped read-only fact tool -> status and source -> grounded response -> TTS. Agent must never invent personal facts, diagnose, change medication or infer ingestion. Missing/stale/conflicting facts prompt uncertainty and offer approved human contact; not an automatic call. No continuous recording by default.
3. Caregiver call requires explicit confirmation; authorised contact selection, token creation, channel join, actual RTC event-based calling/connected/unanswered/failed states. No claim of contact until verified; offer alternative if unavailable.

## Build status / tests
- Portal: supplied responsive design adapted to server requests, reminder CRUD, demo key, pairing, overview, activity and personal fact CRUD/approval/expiry.
- Server: SQLite, independent scheduling, deduplication, acknowledgement/postpone, timestamped events, local memory classification.
- Simulator: paired touch-first UI, automatic visible prompts while open, optional browser speech, example memory queries. No real hardware, no Agora, no real calls. Not all prompt modes implemented; no offline cache or full accessibility/profile management.
- Tests: API flow, authentication rejection, one-time pairing, duplicate event prevention, acknowledgement, medication verification, four memory statuses, CRUD. Browser layout and real hardware not validated.

## Next build gates
1. Run local demonstration and verify mobile view. 2. Implement production-style profile isolation and safer authentication. 3. Verify board firmware and local timekeeping; implement native device sync and offline scheduling. 4. Validate Agora native or gateway voice and RTC, add real call-state UI. 5. Review accessibility, privacy, consent and care workflow with intended users and professionals. Do not use with real patients before appropriate validation.
