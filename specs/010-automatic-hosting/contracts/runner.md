# Contract: Runner on Another Server

As today: one connection is one container, with lines of JSON. New:

- **Door**: port 8443 with TLS 1.2 and a shared secret (R2). Without `RUNNER_SECRET`, the Runner listens as today, only inside the main server.
- **On other servers only `shop` is allowed**, and never `check` or `preview`.
- **Question** `{"ask": "look"}` is answered with one line, and the connection ends:

```json
{"look": {"memory": 41, "disk": 23, "load": 12, "open": 3, "most": 6, "version": "…"}}
```

Percent of the whole server, from the system's own numbers. No names of stores.

- **Environment**: `RUNNER_SECRET`, `SANDBOX_IMAGE`, `SANDBOX_RUNTIME=runsc`, `MOST_SHOPS`. Nothing else.
