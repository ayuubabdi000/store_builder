// Runs once, when the database is first created. The passwords come from the server's settings.
const name = "store_builder";
const copy = "store_builder_restore_test";
const admin = db.getSiblingDB("admin");
const password = (key) => {
  if (!process.env[key]) throw new Error(`${key} is missing`);
  return process.env[key];
};

// The application can read and write records, but cannot change collections, rules, or indexes.
admin.createRole({
  role: "storeBuilderApp",
  privileges: [{ resource: { db: name, collection: "" }, actions: ["find", "insert", "update", "remove"] }],
  roles: [],
});
admin.createUser({ user: "sb_app", pwd: password("MONGO_APP_PASSWORD"), roles: ["storeBuilderApp"] });
admin.createUser({
  user: "sb_migrate",
  pwd: password("MONGO_MIGRATE_PASSWORD"),
  roles: [{ role: "dbOwner", db: name }],
});
// Can copy the real records, but can only write to a separate database that tests the copy.
admin.createUser({
  user: "sb_backup",
  pwd: password("MONGO_BACKUP_PASSWORD"),
  roles: [{ role: "read", db: name }, { role: "dbOwner", db: copy }],
});
