const { DatabaseSync } = require("node:sqlite");
const { filename } = require("../src/db/demo");
const cities = [
  // city, ZIP, relative frequency, base dollars per sq ft, construction year center
  ["Detroit", "48201", 24, 111, 1945], ["Ann Arbor", "48103", 14, 233, 1977],
  ["Grand Rapids", "49503", 15, 165, 1968], ["Lansing", "48910", 10, 118, 1960],
  ["Ypsilanti", "48197", 7, 153, 1974], ["Novi", "48375", 6, 209, 1994],
  ["Flint", "48503", 7, 80, 1953], ["Dearborn", "48124", 7, 142, 1958],
  ["Troy", "48084", 6, 202, 1983], ["Kalamazoo", "49007", 4, 136, 1962],
];
const market = cities.flatMap(row => Array(row[2]).fill(row));
const streets = ["Oak", "Liberty", "Cherry", "Huron", "Birch", "Maple", "Pine", "Hill"];
let seed = 20261223;
function random() {
  seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
  return seed / 4294967296;
}
function listing(i) {
  const [city, zip, , rate, center] = market[Math.floor(random() * 100)];
  const type = random() < 0.7 ? "House" : random() < 0.68 ? "Condo" : "Townhouse";
  const detached = type === "House";
  const year = Math.min(2026, Math.round(center + (random() + random() - 1) * 81
    + (detached ? 0 : 20)));
  const beds = Math.max(1, Math.round(random() * 3 + random() * 2 + (detached ? 1 : 0)));
  const sqft = Math.round(370 + beds * (240 + random() * 290) + random() * 470);
  const baths = Math.max(1, Math.round((sqft / 970 + random() - 0.25) * 2) / 2);
  const garage = Number(random() < (detached ? 0.65 : 0.34) + (year - 1970) / 250);
  const lot = type === "Condo" ? null : +(0.04 + random() ** 2 * (detached ? 1.1 : 0.16)).toFixed(4);
  const price = Math.round((sqft * rate * (0.73 + random() * 0.48 + (year - 1960) / 480)
    + garage * 13000 + lot * 37000) / 500) * 500;
  const status = random() < 0.76 ? "Active" : random() < 0.6 ? "Pending" : "Closed";
  const date = new Date(Date.UTC(2026, 11, 1) - Math.floor(random() * 365) * 86400000);
  return ["SYN" + String(i).padStart(6, "0"),
    (100 + i % 9700) + " Demo " + streets[i % streets.length] + " St",
    city, "MI", zip, price, beds, baths, sqft, "[]", null, null, "Synthetic listing for testing.",
    year, lot, date.toISOString().slice(0, 10), type, garage, status];
}
function seedDatabase(db, size = 53000) {
  db.exec(`BEGIN;
    DROP TABLE IF EXISTS rets_property;
    DROP TABLE IF EXISTS rets_openhouse;
    CREATE TABLE rets_property(
      L_ListingID TEXT PRIMARY KEY, L_Address TEXT, L_City TEXT, L_State TEXT, L_Zip TEXT,
      L_SystemPrice INTEGER, L_Keyword2 INTEGER, LM_Dec_3 REAL, LM_Int2_3 INTEGER, L_Photos TEXT,
      LMD_MP_Latitude REAL, LMD_MP_Longitude REAL, L_Remarks TEXT, YearBuilt INTEGER,
      LotSizeAcres REAL, ListingContractDate TEXT, L_Type_ TEXT, GarageYN INTEGER, StandardStatus TEXT
    );
    CREATE TABLE rets_openhouse(L_ListingID TEXT, OpenHouseDate TEXT, OH_StartTime TEXT,
      OH_EndTime TEXT, all_data TEXT);`);
  seed = 20261223;
  const insert = db.prepare("INSERT INTO rets_property VALUES (" + Array(19).fill("?") + ")");
  for (let i = 1; i <= size; i++) insert.run(...listing(i));
  db.exec("COMMIT");
}
if (require.main === module) {
  require("node:fs").mkdirSync(require("node:path").dirname(filename), { recursive: true });
  const db = new DatabaseSync(filename);
  seedDatabase(db);
  db.close();
  console.log("Created 53,000 synthetic Michigan listings");
}
module.exports = { seedDatabase };
