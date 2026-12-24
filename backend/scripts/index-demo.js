const { DatabaseSync } = require("node:sqlite");
const { filename } = require("../src/db/demo");
const db = new DatabaseSync(filename);
db.exec(`CREATE INDEX IF NOT EXISTS demo_city_price ON rets_property
  (LOWER(TRIM(L_City)), L_SystemPrice, L_ListingID, L_Keyword2);
  ANALYZE;`);
db.close();
