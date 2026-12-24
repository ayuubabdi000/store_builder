#!/bin/bash
# Copies the database and the kept storefronts every night, and proves that the copy can be used.
#   backup.sh nightly            every night at 02:30 UTC
#   backup.sh now                once
#   backup.sh check <file>       restores a copy into a separate database, and counts its records
#   backup.sh restore <file>     replaces the real database (needs the administrator address)
set -euo pipefail
umask 077
KEEP=14
NAME=store_builder
COPY=store_builder_restore_test

# The address holds a password, so it goes through a file and never through the list of programs.
config() {
  local file
  file=$(mktemp)
  printf 'uri: "%s"\n' "$1" > "$file"
  echo "$file"
}

count() { # records in each collection of one database
  BACKUP_COUNTS_IN="$1" mongosh --quiet --nodb --eval '
    const found = connect(process.env.BACKUP_URI).getSiblingDB(process.env.BACKUP_COUNTS_IN);
    const names = found.getCollectionInfos({ type: "collection" }).map((c) => c.name).sort();
    print(names.filter((n) => !n.startsWith("system.")).map((n) => `${n}=${found[n].countDocuments({})}`).join(" "));'
}

check() {
  local settings
  settings=$(config "$BACKUP_URI")
  mongorestore --quiet --config="$settings" --archive="$1" --gzip --drop \
    --nsFrom="$NAME.*" --nsTo="$COPY.*"
  rm -f "$settings"
  local restored
  restored=$(count "$COPY")
  BACKUP_COUNTS_IN="$COPY" mongosh --quiet --nodb --eval '
    connect(process.env.BACKUP_URI).getSiblingDB(process.env.BACKUP_COUNTS_IN).dropDatabase();' > /dev/null
  [[ "$restored" == *migrations=* ]] || { echo "BACKUP FAILED: the copy is empty"; return 1; }
  echo "restored: $restored"
}

now() {
  local file settings
  file="/backups/$NAME-$(date -u +%Y-%m-%d-%H%M%S)"
  settings=$(config "$BACKUP_URI")
  mongodump --quiet --config="$settings" --db="$NAME" --gzip --archive="$file.new"
  rm -f "$settings"
  tar -czf "$file.storefronts.tar.gz" -C /data/storefronts .
  check "$file.new"
  mv "$file.new" "$file.archive.gz" # only a copy that was tested gets its final name
  ls -1t /backups/*.archive.gz | tail -n +$((KEEP + 1)) | while read -r old; do
    rm -f "$old" "${old%.archive.gz}.storefronts.tar.gz"
  done
  rm -f /backups/*.new
  echo "BACKUP OK: $file.archive.gz ($(du -h "$file.archive.gz" | cut -f1))"
}

case "${1:-}" in
  nightly)
    while true; do
      wait_for=$(($(date -u -d '02:30' +%s) - $(date -u +%s)))
      ((wait_for > 0)) || wait_for=$((wait_for + 86400))
      sleep "$wait_for"
      "$0" now || echo "BACKUP FAILED"
    done
    ;;
  now) now ;;
  check) check "$2" ;;
  restore)
    settings=$(config "$RESTORE_URI")
    mongorestore --config="$settings" --archive="$2" --gzip --drop --nsInclude="$NAME.*"
    rm -f "$settings"
    ;;
  *) echo "use: backup.sh nightly | now | check <file> | restore <file>" && exit 2 ;;
esac
