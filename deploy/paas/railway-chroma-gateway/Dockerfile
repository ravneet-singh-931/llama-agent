FROM nginx:1.31.11-alpine3.24

COPY nginx.conf.template /etc/nginx/nginx.conf.template
COPY entrypoint.sh /usr/local/bin/chroma-gateway-entrypoint
RUN chmod 0755 /usr/local/bin/chroma-gateway-entrypoint

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/chroma-gateway-entrypoint"]
