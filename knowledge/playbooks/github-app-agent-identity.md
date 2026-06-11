# Playbook: GitHub App identity for agents (`bst-sa-agent[bot]`)

> **See One, Do One, Teach One** — distilled from the live #59 provisioning run, 2026-06-11.
> Official reference: <https://docs.github.com/en/apps/creating-github-apps/>

## Why an App, not a PAT

All agents sharing the operator's PAT means self-approval is blocked only by convention and the
audit log attributes agent actions to a human. A GitHub App gives a structural `…[bot]` actor:
authorship becomes provable, not asserted (see AGENTS.md § Comment signatures warning).

## The six traps we hit (in order)

1. **Manifest flow: `hook_attributes.url` is required even when `active: false`.**
   GitHub's error says only `"url" wasn't supplied` — it means the *webhook* URL, not the
   top-level `url`. Supply an inert URL or skip the manifest flow entirely.
2. **Local-file JS may be blocked.** A `file://` page that fills the manifest `<input>` via
   `<script>` can submit an empty form. Bake the JSON into the `value` attribute (HTML-escaped),
   or just use the plain form — it was the fastest path in the end.
3. **The App-ID catch-22.** The REST API only reveals an App ID to a JWT — which you can't build
   without the App ID. For a private App, the ID is *owner-page-only*
   (`github.com/settings/apps/<slug>`, top of page). Plan for one human paste.
   (Newer alternative: the **Client ID** is also accepted as JWT `iss`.)
4. **Page-scrape numbers lie.** The public app page HTML contains telemetry IDs that look like
   App IDs (`octolytics… app_id`) but are not. Only the settings page number works.
5. **"Installed" ≠ "has access".** An installation can exist with
   `{"total_count": 0, "repository_selection": "selected"}` — zero repos. Verify with
   `GH_TOKEN=<inst-token> gh api /installation/repositories` and expect your repo in the list,
   not just a 200.
6. **The creation form silently keeps "No access" on every permission.** A zero-permission App
   shows "No repositories — this App does not require access" on its installation page (no
   repository selector at all), which masquerades as trap 5. Diagnose with the JWT: `GET /app`
   (app-level perms) vs `GET /app/installations` (installation-level) — app perms set but
   installation `{}` means a pending permission update awaiting installer acceptance. Fix chain:
   App settings → Permissions & events → set perms → Save → installer ACCEPTS the update on the
   installation page → selector appears → grant repo → Save. Each hop is a separate page.

## Do One — the working sequence

1. **Create** (browser, plain form): name `bst-sa-agent`, homepage = repo URL, **Webhook → Active
   unchecked**, Repository permissions Contents/Issues/Pull requests/Workflows = R/W,
   install target = this account only.
2. **Key**: Generate private key → bridge to `keys/bst-sa-agent.private-key.pem` (chmod 600).
   **Verify the fingerprint**: `openssl rsa -in key.pem -pubout -outform DER | openssl sha256
   -binary | base64` must equal the SHA256 GitHub displays. Delete the Downloads copy.
3. **Record** App ID (human paste) → `keys/bst-sa-agent.app-id` (600).
4. **Install** on the repo AND confirm repository access is non-empty (trap 5).
5. **Token**: `export GH_TOKEN=$(bash keys/agent-token.sh)` — builds the RS256 JWT
   (`iss`=App ID, 9-min expiry), exchanges via `/app/installations/{id}/access_tokens`;
   installation tokens live 1 hour.
6. **Verify attribution**, not just access: post a comment with the token and confirm the author
   shows as `bst-sa-agent[bot]`.

## Teach One — quick checks

- Token works but `/user` 404s? Normal — installation tokens are not user tokens; verify via
  `/installation/repositories` and comment attribution instead.
- Token mints but repo list empty → trap 5, fix repository access on
  `github.com/settings/installations/<id>`.
- JWT rejected → clock skew (use `iat = now-60`) or wrong issuer (App ID vs Client ID).

## Artifacts in this repo

- `keys/agent-token.sh` — JWT → installation-token exchange (no deps beyond openssl+curl+python3)
- `keys/convert-app-code.sh` — manifest-flow code conversion (kept for reference; form path preferred)
- `keys/provision-bst-agent.sh` — the #60 OS-user companion (operator sudo)
