# ElevenLabs API error responses that differ from the documentation

While building Readout, a text-to-speech app on the ElevenLabs API, I checked the error handling
against the live API. Three error responses differ from what the documentation describes. A client
written from the docs alone gets each of them wrong. This note records what the docs say, what
the API actually sent, and what would fix the gap, in case it is useful to the ElevenLabs team.

- **Recorded:** 16 December 2026, against `https://api.elevenlabs.io`.
- **Endpoints:** `POST /v1/text-to-speech/{voice_id}/stream` and `GET /v1/user/subscription`.
- **Model:** `eleven_multilingual_v2`.
- **Key:** a restricted key, plus a made-up key for case 1.
- **Request ids:** included for each response, so the requests can be traced.
- **Documentation compared:**
  - [Errors](https://elevenlabs.io/docs/eleven-api/resources/errors), the API reference's error
    page;
  - [API - Error Code 400 or 401](https://elevenlabs.io/docs/help-center/technical/api-error-code-400-or-401),
    the help-centre article.

## Summary

| Case | Documented | Sent by the live API |
|---|---|---|
| 1. Wrong API key | `invalid_api_key`, type `authentication_error`: **401** | **400**, type `authentication_error`, code `invalid_api_key` |
| 2. Valid key without a permission | `insufficient_permissions`, type `authorization_error`: **403** | **401**, type `authentication_error`, code `unauthorized`, the reason only in `status`: `missing_permissions` |
| 3. Key over its own credit limit | `insufficient_credits`, type `payment_required`: **402** | **401**, type `invalid_request`, code `quota_exceeded` |

All three responses carry both `code` and `status`. The Errors page describes `status` as "a legacy
field that is no longer used, instead use the `code` property". In case 2, though, `status` is the
only field that names the actual problem.

Rate limiting (429) was not tested: triggering it would take more concurrent paid generations
than the plan allows.

## 1. A wrong API key returns 400, not 401

**Documented.**
- The Errors page lists `invalid_api_key` ("The provided API key is invalid.") under type
  `authentication_error`, which it gives HTTP status 401.
- The help-centre article's example for `invalid_api_key` is also a 401.

**Sent.** A request with a made-up key (`sk_` followed by 48 zeros), on both endpoints:

```
HTTP 400
{"detail": {"type": "authentication_error", "code": "invalid_api_key",
            "message": "API key is invalid.", "status": "invalid_api_key",
            "request_id": "cbf3b1d5d330c7874f5f161c140640c8", "param": "api_key"}}
```

The speech endpoint returned the same response (request id `a16e1165e6efec6d2b96891a97ef41fe`).

**Why it matters.** A client that maps by HTTP status treats a 400 as a bad request or a server
fault, not as a bad key. Readout first reported a mistyped key as "ElevenLabs couldn't complete the
request" (502) instead of "ElevenLabs rejected the API key" (401). The response's own `type`
(`authentication_error`, documented as 401) contradicts its HTTP status.

**Suggested fix.** Send 401 for `invalid_api_key`, as documented. Otherwise, document that it
comes with 400.

## 2. A key without a permission: 401 `unauthorized`, reason only in `status`

**Documented.**
- The Errors page lists `insufficient_permissions` ("You do not have the required permissions for
  this action.") under type `authorization_error`, which it gives HTTP status 403.
- It lists `unauthorized` under `authentication_error` as "Authentication is required to access
  this resource."
- `missing_permissions` doesn't appear in either page.

**Sent.** A restricted key with Text to Speech access, but without User access (shown as "User: No Access" when the key is created),
calling `GET /v1/user/subscription`. The same key generated speech successfully, so it was
authenticated.

```
HTTP 401
{"detail": {"type": "authentication_error", "code": "unauthorized",
            "message": "The API key you used is missing the permission user_read to execute this operation.",
            "status": "missing_permissions",
            "request_id": "0d347782fb90de2dd3127f9ccb77dcca"}}
```

The same response came back on a second call (request id `abdfeb15ddf6a45686c9a705088e9987`).

**Why it matters.**
- By the docs, this is an authorization problem: the key works, but lacks a permission. A client
  should be able to tell "your key is wrong" from "your key can't do this", for example to keep
  working with a restricted key and just hide the credit balance.
- The response says the opposite. The HTTP status, the `type` and the `code` all say
  authentication failed. Only the `status` field, which the docs ask clients to ignore, says
  `missing_permissions`. The message says it too, but in prose.
- A client following the docs (read `code`) reports a working key as invalid. Readout did, until
  it started reading both fields.

**Suggested fix.** Send 403 with type `authorization_error` and code `insufficient_permissions`, as
documented, and keep `missing_permissions` in `status` for older clients. Otherwise, document
`missing_permissions`, and state that `status` can carry a more specific reason than `code`.

## 3. A key over its own credit limit: 401 `quota_exceeded`, not 402

**Documented.**
- The Errors page lists `insufficient_credits` ("Your account does not have enough credits for
  this operation.") under type `payment_required`, which it gives HTTP status 402.
- It doesn't list `quota_exceeded`.
- The help-centre article mentions `quota_exceeded` ("You have insufficient quota to complete the
  request.") without an HTTP status.

**Sent.** A restricted key whose per-key credit limit ("Usage Limits (Credits): Per credit refresh
period") was set to 10, after it had already used more than that in the period, calling the speech
endpoint for a 59-character text. The account itself had over 65,000 credits left.

```
HTTP 401
{"detail": {"type": "invalid_request", "code": "quota_exceeded",
            "message": "This request exceeds your API key (Readout - Simple TTS App) quota of 10. You have 0 credits remaining, while 24 credits are required for this request.",
            "status": "quota_exceeded",
            "request_id": "597bc794c114e4a2c3354d6b5243401c"}}
```

No audio was generated and no credits were charged.

**Why it matters.**
- A 401 reads as "bad key", so a client mapping by status tells the user their key was rejected,
  when it just needs a higher limit.
- The `type` is `invalid_request`, which the Errors page gives HTTP status 400, so the type
  contradicts the status here too.
- The code isn't in the error reference at all, so a client can only handle it if it knows about
  it from elsewhere.

**Suggested fix.**
- Send 402 with type `payment_required` for a key over its credit limit. Use a code that tells it
  apart from an empty account, for example `insufficient_credits`, or `quota_exceeded` documented
  as "the API key's own credit limit".
- Add `quota_exceeded` to the Errors page.

## Smaller observations

- **The legacy `status` field.** The Errors page's own example body still includes `status`, and
  the help-centre article's examples use `status` as the error identifier. Together with case 2,
  this suggests `status` is still meaningful and shouldn't be described as no longer used.
- **Credits charged.** The listed rate for `eleven_multilingual_v2` is 1 credit per character, and
  `GET /v1/models` returns `character_cost_multiplier: 1.0` and `cost_discount_multiplier: 1.0`
  for it.
  - This account was charged about 0.4 per character: 24 credits for 59 characters, then 84 for
    209 and 83 for 207, confirmed in the dashboard's request log.
  - This may well be an account-specific discount rather than a bug. It does mean the
    `character-cost` response header is the only reliable source for what a request costs. Every
    speech response sends it, which is very useful.
  - The docs name this header inconsistently: `character-cost` in some examples,
    `x-character-count` in others. The live API sends `character-cost`.
- **Neighbour text.** `previous_text` and `next_text` were not billed: a 59-character request cost
  24 credits both with and without 200 characters of `next_text`. Stating that in the docs would
  help clients estimate costs.

## How to reproduce

Replace the keys with your own. Cases 2 and 3 need a restricted key set up as described above.

```sh
# 1. A made-up key: 400 invalid_api_key
curl -s -w '\nHTTP %{http_code}\n' https://api.elevenlabs.io/v1/user/subscription \
  -H "xi-api-key: sk_000000000000000000000000000000000000000000000000"

# 2. A restricted key without "User: Access": 401 unauthorized / missing_permissions
curl -s -w '\nHTTP %{http_code}\n' https://api.elevenlabs.io/v1/user/subscription \
  -H "xi-api-key: $RESTRICTED_KEY_WITHOUT_USER_READ"

# 3. A key whose own credit limit is below the request's cost: 401 quota_exceeded
curl -s -w '\nHTTP %{http_code}\n' -o - \
  "https://api.elevenlabs.io/v1/text-to-speech/nPczCjzI2devNBz1zQrb/stream?output_format=mp3_44100_128" \
  -H "xi-api-key: $KEY_OVER_ITS_CREDIT_LIMIT" -H "Content-Type: application/json" \
  -d '{"text": "Short probe sentence for measuring the cost of one request.", "model_id": "eleven_multilingual_v2"}'
```

## How Readout handles these

Readout reads both `code` and `status`, and maps the documented and the observed reasons alike. In
`backend/app/eleven.py`:
- `invalid_api_key` means an invalid key, whatever the HTTP status, so 401.
- On `GET /v1/user/subscription` (Readout's `/v1/me`), `insufficient_permissions` or
  `missing_permissions` means a restricted key: valid for speech, credit balance unknown.
  Elsewhere a refusal like that is reported as a rejected key (401), since the request can't
  proceed.
- `insufficient_credits` or `quota_exceeded` means out of credits, so 402.
- Anything else is mapped by HTTP status.

The responses above are kept as test fixtures in `backend/tests/test_eleven_http.py`, so the
behaviour stays covered.
