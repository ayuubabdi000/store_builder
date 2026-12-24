#!/bin/bash
# Starts the replica set on first run, then reports healthy once it accepts writes.
mongosh --quiet --eval '
  const admin = db.getSiblingDB("admin");
  admin.auth("root", process.env.MONGO_INITDB_ROOT_PASSWORD);
  try { rs.status() } catch (e) {
    rs.initiate({ _id: "rs0", members: [{ _id: 0, host: "localhost:27017" }] });
  }
  if (!db.hello().isWritablePrimary) quit(1);'
