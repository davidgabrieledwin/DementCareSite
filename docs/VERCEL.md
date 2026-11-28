# Vercel deployment (fictional browser demo)

Import this repository into Vercel using the default root directory, main branch and the Other framework preset. The root vercel.json disables build/install steps and serves only public/. public/index.html is the standalone browser demonstration. It contains fictional data, local browser storage and simulated device features; reminders run only while the demo page is open. Do not enter real patient information or rely on it for care.

The FastAPI/SQLite local application remains unchanged. It is not deployed by this configuration. A production backend requires persistent storage, a reliable scheduling service or device-local scheduler, proper authentication, consent controls, secure device pairing, and validated Agora integration.
