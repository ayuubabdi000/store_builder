# The database, its users, and its backups. Build from this folder.
FROM mongo:9
COPY users.js /docker-entrypoint-initdb.d/users.js
COPY start.sh health.sh backup.sh /usr/local/bin/
# The worker (10001) must be able to write to the shared folder, whichever program starts first.
RUN chmod 755 /usr/local/bin/*.sh && mkdir -p /backups /signs /data/storefronts && chown 10001 /data/storefronts
CMD ["start.sh"]
