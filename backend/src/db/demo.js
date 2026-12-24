// This path is fixed so the demo cannot accidentally open a configured MySQL DB.
const { DatabaseSync } = require("node:sqlite");
const path = require("node:path");
const filename = path.resolve(__dirname, "../../../database/synthetic.sqlite");
function openDemo() {
  const db = new DatabaseSync(filename, { readOnly: true });
  const execute = async (sql, params = []) => [db.prepare(sql).all(...params)];
  return { execute, query: execute, close: () => db.close(), synthetic: true };
}
module.exports = { filename, openDemo };
