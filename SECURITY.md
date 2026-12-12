# Security policy

eurosearch sits in front of Immich and handles every user's session token, so security issues matter.

## Reporting

Please **do not open a public issue** for a vulnerability. Use GitHub's private reporting instead:
[Report a vulnerability](../../security/advisories/new).

You will get a reply within a week. Please include the version (or commit), your setup and steps to reproduce.

## Supported versions

Only the latest release gets fixes.

## Design notes

- Each search is sent to Immich with the requesting user's own session; the add-on has no admin key of its own.
- Tokens are never written to disk or logs. A SHA-256 hash of them is kept in memory as the key of a 30-minute cache of the user's place names.
- Only `POST /api/search/smart` is routed to the add-on (see [`docker/Caddyfile`](docker/Caddyfile)); everything else goes straight to Immich.
- Nothing leaves your server: translation and spell checking run locally.
