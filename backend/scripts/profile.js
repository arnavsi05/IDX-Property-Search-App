const { DatabaseSync } = require("node:sqlite");
const { filename } = require("../src/db/demo");
const { search } = require("../src/routes/search");
const db = new DatabaseSync(filename, { readOnly: true });
const workload = ["Ann Arbor", "Novi", "Detroit", "Troy", "Dearborn"].map(city =>
  search({ city, minPrice: "300000", beds: "3", sortBy: "L_SystemPrice" }));
for (const [sql, args] of [workload[0].count, workload[0].data]) {
  console.log(db.prepare("EXPLAIN QUERY PLAN " + sql).all(...args).map(r => r.detail));
}
const samples = [];
for (let i = -10; i < 100; i++) {
  const { count, data } = workload[(i + 10) % workload.length];
  const start = performance.now();
  for (const [sql, args] of [count, data]) db.prepare(sql).all(...args);
  if (i >= 0) samples.push(performance.now() - start);
}
samples.sort((a, b) => a - b);
console.log({ p50: samples[49], p95: samples[94] });
db.close();
