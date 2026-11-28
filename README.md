# Proposal Dashboard

Shared dashboard for well proposals and workovers: intake, review chain (Johnny, Blake, Jordan), response deadlines, notes, documents.

- Static site: `public/index.html`, settings in `vercel.json`. No build step.
- Data: Supabase project `row-tracker`, private schema `pd` (separate from the ROW Tracker's `rw` schema). Entry points are `pd_pull`, `pd_save`, `pd_file_put`, `pd_file_get`; each checks a workspace code first. Only code hashes are stored.
- Open with `https://<site>/#k=<code>`; the device remembers the code and clears it from the address bar.
- Turn a code off: `update pd.access_codes set revoked_at = now() where code_hash = pd.code_hash('<code>');`
- Demo workspace holds fictional data only.
