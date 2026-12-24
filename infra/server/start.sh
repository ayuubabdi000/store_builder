#!/bin/bash
# A replica set with sign-in needs a key file. It has one member, so a new key every time is fine.
set -e
head -c 512 /dev/urandom | base64 -w 0 > /tmp/keyfile
chown mongodb /tmp/keyfile
chmod 400 /tmp/keyfile
exec docker-entrypoint.sh mongod --replSet rs0 --keyFile /tmp/keyfile --bind_ip_all --wiredTigerCacheSizeGB 0.5
