const express = require("express");
const request = require("supertest");
process.env.IDX_DEMO = "1";
const pool = require("../src/db/pool");
const app = express().use("/api/properties", require("../src/routes/properties"));
afterAll(() => pool.close());
const get = query => request(app).get("/api/properties?" + query);
test.each(["beds=1&beds=2", "city=x&city=y", "limit=1e1", "offset=-1", "zipcode=x",
  "maxYear=1999&minYear=2001", "garage=1", "minSqft=1.5", "status=Sold",
  "sortOrder=ASC", "prefer=__proto__", "prefer=lot,lot", "preferCity=1", "other=x",
  "city='OR+1=1", "propertyType=House&excludeType=House", "sortBy=YearBuilt;DELETE"])(
  "rejects %s", async query => {
    const res = await get(query);
    expect(res.status).toBe(400);
    expect(res.body.code).toBe("invalid_request");
  });
test("combines filters, returns stable nonoverlapping pages and real details", async () => {
  const q = "city=+ANN+arbor&minSqft=1500&beds=3&baths=2&garage=true&propertyType=House" +
    "&maxPrice=550000&minYear=1960&status=Active&sortBy=YearBuilt&sortOrder=DESC";
  const { body } = await get(q + "&limit=10");
  expect(body.total).toBeGreaterThan(10);
  expect((await get(q + "&limit=5&offset=5")).body.results).toEqual(body.results.slice(5));
  for (const [index, row] of body.results.entries()) {
    expect(row).toMatchObject({ L_City: "Ann Arbor", GarageYN: 1, L_Type_: "House", StandardStatus: "Active" });
    expect(row.L_Keyword2 >= 3 && row.LM_Dec_3 >= 2 && row.LM_Int2_3 >= 1500 &&
      row.L_SystemPrice <= 550000 && row.YearBuilt >= 1960).toBe(true);
    if (index) expect(row.YearBuilt).toBeLessThanOrEqual(body.results[index - 1].YearBuilt);
  }
  const detail = await request(app).get("/api/properties/" + body.results[0].L_ListingID);
  expect(detail.body).toMatchObject(body.results[0]);
});
test("exposes synthetic inventory and applies global preference ordering", async () => {
  const filters = await request(app).get("/api/properties/filters");
  expect(filters.body.synthetic).toBe(true);
  expect(filters.body.locations).toHaveLength(10);
  const result = await get("preferCity=Troy&prefer=newer,larger");
  expect(result.body.results[0]).toMatchObject({ L_City: "Troy", YearBuilt: 2026 });
  expect((await get("maxPrice=1")).body).toMatchObject({ results: [], total: 0 });
});
