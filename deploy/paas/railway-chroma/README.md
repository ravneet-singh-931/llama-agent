# Railway Chroma + authenticated gateway

The Render API needs a persistent vector index, so this deploys the pinned Chroma
server on a Railway Volume. The API is on Render and cannot reach Railway's private
DNS. Expose **only the gateway** publicly: the gateway checks a Bearer token, then
forwards requests over Railway's private network to Chroma.

> **Why a gateway?** The pinned `chromadb/chroma` image starts Chroma's Rust
> `chroma run` frontend. Chroma's Python `CHROMA_SERVER_AUTHN_PROVIDER` and
> `CHROMA_SERVER_AUTHN_CREDENTIALS` settings do not enable authentication in that
> frontend. A response from `/api/v2/auth/identity` with an empty `user_id` is the
> default unauthenticated identity—not proof of access control. Do not publish the
> Chroma service directly.

## 1. Chroma backend service

1. Create a Railway service from this repository's `main` branch.
2. Set **Root Directory** to `deploy/paas/railway-chroma`.
3. Attach a persistent Railway Volume at **`/chroma/chroma`**.
4. Keep the service on Railway private networking only. **Do not generate a public
   domain for this backend.** It listens on port `8000`; the gateway reaches it by
   its Railway private hostname.
5. In the Chroma service's Railway **Networking** panel, copy its exact private
   hostname for the gateway's `CHROMA_UPSTREAM_HOST`. Confirm this service is the
   dedicated Chroma backend, not the API, MCP, or Phoenix service.

The Dockerfile starts Chroma with data under `/chroma/chroma`. Leave the Chroma
server-auth variables unset; this image's Rust frontend does not use them.

## 2. Bearer-auth gateway service

1. Create a second Railway service from the same repository and `main` branch.
2. Set **Root Directory** to `deploy/paas/railway-chroma-gateway`. Railway detects
   its Dockerfile; it listens on port `8080`.
3. Add these service variables:

   ```text
   CHROMA_GATEWAY_TOKEN=<64-character-random-hex-token>
   CHROMA_UPSTREAM_HOST=<Chroma service's private hostname>
   CHROMA_UPSTREAM_PORT=8000
   ```

   Generate the token locally, for example with
   `python -c "import secrets; print(secrets.token_hex(32))"`. Set the gateway token
   only in Railway's Variables UI and Render's `CHROMA_SERVER_TOKEN`; do not paste
   it into chat or commit it. The gateway rejects requests without the exact
   `Authorization: Bearer <token>` header and strips that header before forwarding
   to the private Chroma service.
4. Generate a public HTTPS domain **for the gateway**, targeting port `8080`.
   Do not re-enable public networking on the Chroma backend.

**Gateway security check:** with no token, `/api/v2/auth/identity` must return
`401`. `/health` intentionally returns `200` for the platform liveness probe and
contains no database information. Chroma's own heartbeat may be open if accessed
privately; the public gateway requires a token for every path except `/health`.

## 3. Render API service

Set these variables on Render's API service:

```text
CHROMA_SERVER_URL=https://<gateway-public-domain>
CHROMA_SERVER_TOKEN=<the-same-token-as-CHROMA_GATEWAY_TOKEN>
```

Use the gateway's public HTTPS URL, not either Railway private hostname and not
`localhost`. Save and redeploy the API. The Render client sends the token as a
Bearer header; the gateway validates it before forwarding. Configured remote
failures raise instead of silently falling back to Render's ephemeral local disk.

## 4. End-to-end RAG persistence test

1. Upload a small, non-sensitive `.txt` file with a distinctive fact.
2. Ask a question whose answer appears only in that file; confirm the answer is
   grounded and cites the filename.
3. Restart or redeploy the **Render API** (leave the Chroma backend and its Volume
   running), then ask again. The same answer and citation confirm indexed chunks
   survived the API restart.

Check Railway's current service and persistent-volume pricing before deploying.
The Railway Volume—not Render's filesystem—is what keeps indexed document chunks
across API restarts and redeploys.
