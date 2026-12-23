// Runs once, when the local database is first created. Local passwords only.
const names = ["store_builder", "store_builder_test"];
const admin = db.getSiblingDB("admin");

// The application can read and write records, but cannot change collections, rules, or indexes.
admin.createRole({
  role: "storeBuilderApp",
  privileges: names.map((name) => ({
    resource: { db: name, collection: "" },
    actions: ["find", "insert", "update", "remove"],
  })),
  roles: [],
});
admin.createUser({ user: "sb_app", pwd: "local-only", roles: ["storeBuilderApp"] });
admin.createUser({
  user: "sb_migrate",
  pwd: "local-only",
  roles: names.map((name) => ({ role: "dbOwner", db: name })),
});
