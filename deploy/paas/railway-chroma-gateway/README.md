# Bearer-auth gateway for Railway Chroma

The gateway is the only public entry point for the Render API. It validates the
exact `Authorization: Bearer <token>` header, then proxies authorized requests to
the Chroma service over Railway's private network. Keep the Chroma backend's
public domain disabled.

## Railway configuration

1. Create a service from this repository, using root directory
   `deploy/paas/railway-chroma-gateway` and branch `main`.
2. Set these service variables:

   ```text
   CHROMA_GATEWAY_TOKEN=<64-character-random-hex-token>
   CHROMA_UPSTREAM_HOST=<Chroma service's private hostname, without scheme>
   CHROMA_UPSTREAM_PORT=8000
   ```

   Generate the token locally with
   `python -c "import secrets; print(secrets.token_hex(32))"`. The entrypoint
   rejects missing, malformed, or non-hex tokens rather than starting open.
3. Generate a public HTTPS domain for the gateway and target port `8080`.
4. In Render, set `CHROMA_SERVER_URL` to this gateway's public HTTPS URL and set
   `CHROMA_SERVER_TOKEN` to the same secret as `CHROMA_GATEWAY_TOKEN`.

`/health` is the one unauthenticated path for Railway's liveness check; it returns
only `ok`. All other paths, including Chroma's heartbeat and identity endpoints,
require the Bearer token. The token is not forwarded to the Chroma backend.

The gateway uses Nginx's reverse proxy with a 100 MB request-body limit, above
the API's 10 MB upload limit to allow for embedding payload expansion. Its default
upstream is port 8000; set the private host explicitly from Chroma's Networking panel.
Nginx resolves that hostname when the gateway starts, so restart the gateway after a
Chroma redeploy if Railway assigns the backend a new private address.
