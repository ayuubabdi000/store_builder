# Contract: Runner on Another Server

As today: one connection is one container, with lines of JSON. New:

- **Door**: port 8443 with TLS 1.2 and a shared secret (R2). Without `RUNNER_SECRET`, the Runner listens as today, only inside the main server. Set but empty or shorter than 32 characters, it does not start.
- **On other servers only `shop` is allowed**, and never `check` or `preview`.
- **Question** `{"ask": "look"}` is answered with one line, and the connection ends:

```json
{"look": {"memory": 41, "disk": 23, "load": 12, "open": 3, "most": 7, "version": "…", "memory_mb": 7940, "disk_mb": 98304, "cpus": 2}}
```

Percent of the whole server, from the system's own numbers, rounded up. `most` is one more than the places, for a new version that is tested. `version` is the end of `SANDBOX_IMAGE`. No names of stores. `memory_mb` is a little less than what the provider sells (about 7,940 instead of 8,192), so places are worked out from the size that was bought.

- **Environment**: `RUNNER_SECRET`, `SANDBOX_IMAGE`, `SANDBOX_RUNTIME=runsc`, `MOST_SHOPS`. Nothing else.
