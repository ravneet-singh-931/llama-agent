# Reuse the exact Chroma server image pinned by docker-compose.yml.
# Railway must mount a persistent Volume at /chroma/chroma.
FROM chromadb/chroma@sha256:1e0b73a187a28757c572acba508c46f48c9e8b0acaf5c20e6d95cdedce1acdf6

EXPOSE 8000

# The upstream image entrypoint is `chroma`; Docker appends this CMD to it.
CMD ["run", "--host", "0.0.0.0", "--port", "8000", "--path", "/chroma/chroma"]
