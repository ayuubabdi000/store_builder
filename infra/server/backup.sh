#!/bin/bash
# Copies the database and the kept storefronts every night, and proves that the copy can be used.
#   backup.sh nightly            every night at 02:30 UTC
#   backup.sh now                once
#   backup.sh check <file>       restores a copy into a separate database, and counts its records
#   backup.sh restore <file>     replaces the real database (needs the administrator address)
set -euo pipefail
umask 077
KEEP=14 # days. As long as an owner has to change their mind about deleting.
NAME=store_builder
COPY=store_builder_restore_test
SIGN=/signs/backup # its time is that of the last good copy. The API looks at it, and the watcher asks the API.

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

sign() { # with the time of a file, or now
  touch ${1:+-r "$1"} "$SIGN"
  chmod 644 "$SIGN" # the API is another user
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
  # Old copies go by age, so that deleted data does not live on in them. The new one always stays.
  find /backups -maxdepth 1 -name '*.archive.gz' -mmin "+$((KEEP * 24 * 60))" \
    ! -path "$file.archive.gz" | while read -r old; do
    rm -f "$old" "${old%.archive.gz}.storefronts.tar.gz"
  done
  rm -f /backups/*.new
  sign
  echo "BACKUP OK: $file.archive.gz ($(du -h "$file.archive.gz" | cut -f1))"
}

# What people asked to delete is newer than the copy, so it is laid aside and put back afterwards.
# The mark tells store-builder-migrate to delete it all again before any other program starts.
keep_deletions() {
  mongosh --quiet --nodb --eval '
    const server = connect(process.env.RESTORE_URI);
    server.getSiblingDB("'"$NAME"'").deletions.aggregate([{ $out: { db: "'"$COPY"'", coll: "kept" } }]);'
}

return_deletions() {
  mongosh --quiet --nodb --eval '
    const server = connect(process.env.RESTORE_URI);
    const real = server.getSiblingDB("'"$NAME"'"), copy = server.getSiblingDB("'"$COPY"'");
    // Finished and withdrawn ones first, because only one request for each may be waiting.
    for (const which of [{ state: { $ne: "waiting" } }, { state: "waiting" }])
      copy.kept.aggregate([{ $match: which }, { $merge: { into: { db: "'"$NAME"'", coll: "deletions" },
        on: "_id", whenMatched: "replace", whenNotMatched: "insert" } }]);
    real.server.updateOne({ _id: "restored" }, { $set: { count: 1 } }, { upsert: true });
    copy.dropDatabase();' > /dev/null
}

case "${1:-}" in
  nightly)
    # A new server gets until its first night. After an update, the newest copy says when it was made.
    [[ -e "$SIGN" ]] || sign "$(find /backups -maxdepth 1 -name '*.archive.gz' | sort | tail -1)"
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
    keep_deletions
    mongorestore --config="$settings" --archive="$2" --gzip --drop --nsInclude="$NAME.*"
    rm -f "$settings"
    return_deletions
    echo "RESTORED. Now press Deploy in Dokploy. It deletes again what had been deleted."
    ;;
  *) echo "use: backup.sh nightly | now | check <file> | restore <file>" && exit 2 ;;
esac
