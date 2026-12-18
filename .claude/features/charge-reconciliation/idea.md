# Charge reconciliation (future feature idea)

Status: idea only, not scheduled. Recorded 2026-12-18 from REVIEW-003 finding 4, at the maintainer's request; best after the Android polish cycle. It touches both `backend/` and `android/`.

## The problem

A chunk that is not cached yet is generated when the app first requests it. If the player cancels that request before the response headers arrive (the listener taps another chunk, skips, or deletes the document in the second or so before audio starts), the server still finishes the generation on purpose, so the paid audio is cached rather than wasted. ElevenLabs has charged the listener's key, but `X-Readout-Credits` went out on a response the app had already dropped. The chunk's next play is a cache hit with 0 credits, so the app's "spent" reads low. In v1 this is documented as a known limitation (Android README, TASK-026).

Stopping the generation when the request is cancelled is not an option: ElevenLabs likely charges once generation starts, so the audio would be lost and still paid for.

## The idea: the server tells the payer on their next request

1. **Who asked.** Each chunk request carries the install id in a header (`X-Readout-Install`), as `POST /v1/documents` already sends `install_id`. Never the key, and never a hash of it.
2. **A small generation record.** When a miss generates audio, the server stores: a generation id, the chunk hash, the credits ElevenLabs charged, and the install that triggered it. It stays as long as the cached audio does.
3. **Two response headers.** Every chunk response, hit or miss, carries `X-Readout-Generation: <id>`. When the requesting install is the one that paid for that generation, it also carries `X-Readout-Your-Charge: <credits>`.
4. **The app records each generation once.** Each chunk stores the last generation id it recorded. The app adds the charge only when it sees a generation id it hasn't recorded, so replays and re-posts never count it twice. This also makes the "spent adds every generation" rule (FIX-018) exact, since a regeneration after expiry has a new id.

Result: the next play of that chunk, even a cache hit, brings the missed charge, and "spent" stays "what you were actually charged".

## Rough scope

- **Backend:** read the install header on chunk GETs; store the generation record next to the cached audio (DiskStore now, R2 when hosted); add the two response headers; tests with the fake ElevenLabs client (a cancelled miss, then a hit from the paying install and from another install); update the API contract in `backend/README.md`.
- **Android:** send the install id on chunk requests; a Room column for the last recorded generation id (a schema migration); the rule in `recordChunkResult`; extend the credit lifecycle test (TASK-027) with a cancelled miss.
- Roughly two kanban items on each side, mostly test work.

## Open questions for the PRD

- Is the install id on chunk requests acceptable under the privacy copy? It is a random id with no account behind it, but the server would then link generations to installs. The trust and privacy copy may need a line.
- What should another install see on a hit? Nothing, as today, since it paid nothing.
- Does a generation record outlive its audio? Probably not: once the audio expires, a new generation gets a new id.
- Is an app-only estimate (marking a cancelled not-fetched chunk "maybe charged") worth anything meanwhile? It was rejected: the app can't tell whether the request reached the server, so it could overcount.
