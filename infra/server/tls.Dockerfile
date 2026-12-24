# Gets a certificate for each preview and store address the first time it is opened. Build from this folder.
FROM caddy:2.10-alpine
COPY Caddyfile /etc/caddy/Caddyfile
