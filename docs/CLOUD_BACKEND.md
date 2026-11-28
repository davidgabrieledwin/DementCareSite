# Persistent FastAPI + SQLite hosting (fictional hackathon only)
The Vercel production demo is intentionally unchanged. Render Blueprint in render.yaml is optional and provisions paid compute and a persistent 1 GB disk only when the account owner approves it. No resource is provisioned by committing this file.

1. Import this repository as a Render Blueprint, review the charges, and approve only if desired. Keep one Uvicorn worker and one service instance. Render generates a private caregiver key.
2. Check the actual service URL /healthz; open its / route and sign in using the private key in the Render environment settings. Do not paste that key into source code or chat. Create a fictional reminder, pair the device at /device, acknowledge it, verify activity and verify persistence after a restart.
3. Once backend URL and smoke tests are verified, configure Vercel to reverse-proxy /api/:path*, /device, /portal.js, and / to that exact HTTPS backend, with the original static demo preserved at /demo. Do not guess the hostname or publish a production switch before verification. The existing FastAPI pages are same-origin and already use relative REST endpoints.
4. Never use real patient information. This single-profile prototype has limited authentication, no production consent/access control, and a best-effort scheduler; it is not a medical system. No actual ESP32 or Agora integration.

Local SQLite is preserved on a mounted persistent disk, not Vercel function temporary storage. Back up the database before future migrations. The service key is generated only by the hosting platform.
