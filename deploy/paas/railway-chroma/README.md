# ChromaDB service for Railway

This deploys the same pinned Chroma image used by the Compose stack. The API is
hosted on Render, so it must reach Chroma through Railway's public HTTPS domain;
Railway's private hostname cannot be reached from Render. The Chroma endpoint is
protected with Chroma's built-in bearer-token authentication.

## Railway service

1. Create a Railway service from this repository.
2. Set its root directory to `deploy/paas/railway-chroma` so Railway builds this
   `Dockerfile`.
3. Add a persistent Railway Volume mounted at `/chroma/chroma`.
4. Set these service variables:

   ```text
   CHROMA_SERVER_AUTHN_PROVIDER=chromadb.auth.token_authn.TokenAuthenticationServerProvider
   CHROMA_SERVER_AUTHN_CREDENTIALS=<long-random-token>
   ```

   Generate a random token locally, for example with
   `python -c "import secrets; print(secrets.token_hex(32))"`. Keep it private.
5. Configure the Railway service to expose port `8000` and create its public
   HTTPS domain. Confirm the service is listening before connecting the API.

## Render API service

Set these variables on the Render API service, using the Railway domain without
an extra path:

```text
CHROMA_SERVER_URL=https://<railway-public-domain>
CHROMA_SERVER_TOKEN=<the-same-token>
```

Save and redeploy the API. The application sends the token as
`Authorization: Bearer ...`, uses TLS for the HTTPS URL, and fails closed if the
remote server cannot be reached or authenticated. It will not silently put
production uploads in Render's local filesystem.

Check Railway's current usage and persistent-volume pricing before deploying.
The Railway volume—not the Render API container—is what keeps indexed document
chunks across API restarts and redeploys.
