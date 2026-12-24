class InvalidFilter extends Error {}
function requireValid(ok, message) {
  if (!ok) throw new InvalidFilter(message);
}
const sorts = ["L_SystemPrice", "ListingContractDate", "LM_Int2_3", "L_Keyword2", "YearBuilt"];
const ranks = {
  newer: "YearBuilt DESC", larger: "LM_Int2_3 DESC", cheaper: "L_SystemPrice ASC",
  garage: "GarageYN DESC", lot: "LotSizeAcres DESC",
};
const numeric = {
  minPrice: ["L_SystemPrice >=", 0, 2147483647, true],
  maxPrice: ["L_SystemPrice <=", 0, 2147483647, true],
  beds: ["L_Keyword2 >=", 1, 100], baths: ["LM_Dec_3 >=", 0, 100, true],
  minSqft: ["LM_Int2_3 >=", 1, 1000000], maxSqft: ["LM_Int2_3 <=", 1, 1000000],
  minYear: ["YearBuilt >=", 1000, 2100], maxYear: ["YearBuilt <=", 1000, 2100],
};
const types = ["House", "Condo", "Townhouse"];
const statuses = ["Active", "Pending", "Closed"];
const keys = new Set([...Object.keys(numeric), "city", "zipcode", "garage", "propertyType",
  "excludeType", "status", "limit", "offset", "sortBy", "sortOrder", "prefer", "preferCity"]);

function number(raw, key, low, high, fractional) {
  const n = Number(raw);
  requireValid((fractional ? /^\d+(\.\d{1,2})?$/ : /^\d+$/).test(raw)
    && n >= low && n <= high, key + " is out of range or malformed");
  return n;
}
function city(value) {
  requireValid(/^[\p{L}][\p{L} .'-]{0,49}$/u.test(value.trim()), "Invalid city");
  return value.trim();
}
function search(q) {
  for (const [key, value] of Object.entries(q)) {
    requireValid(keys.has(key) && typeof value === "string", "Unknown or repeated filter");
  }
  const limit = number(q.limit ?? "20", "limit", 1, 100);
  const offset = number(q.offset ?? "0", "offset", 0, 10000000);
  const clauses = [], values = [];
  function add(sql, value) {
    clauses.push(sql + " ?");
    values.push(value);
  }
  if (q.city !== undefined) {
    clauses.push("LOWER(TRIM(L_City)) = LOWER(?)");
    values.push(city(q.city));
  }
  if (q.zipcode !== undefined) {
    requireValid(/^\d{5}(-\d{4})?$/.test(q.zipcode.trim()), "Invalid zipcode");
    add("TRIM(L_Zip) =", q.zipcode.trim());
  }
  for (const [key, [comparison, ...range]] of Object.entries(numeric)) {
    if (q[key] !== undefined) add(comparison, number(q[key], key, ...range));
  }
  for (const suffix of ["Price", "Year", "Sqft"]) {
    requireValid(!(Number(q["min" + suffix]) > Number(q["max" + suffix])),
      "min" + suffix + " cannot exceed max" + suffix);
  }
  for (const [key, sql, allowed] of [
    ["propertyType", "L_Type_ =", types], ["excludeType", "L_Type_ <>", types],
    ["status", "StandardStatus =", statuses], ["garage", "GarageYN =", ["true", "false"]],
  ]) {
    if (q[key] === undefined) continue;
    requireValid(allowed.includes(q[key]), "Invalid " + key);
    add(sql, key === "garage" ? Number(q[key] === "true") : q[key]);
  }
  requireValid(!q.propertyType || q.propertyType !== q.excludeType, "Conflicting propertyType");
  const order = [], orderValues = [];
  if (q.sortBy !== undefined || q.sortOrder !== undefined) {
    requireValid(sorts.includes(q.sortBy), "Invalid sortBy");
    const direction = (q.sortOrder ?? "ASC").toUpperCase();
    requireValid(["ASC", "DESC"].includes(direction), "Invalid sortOrder");
    order.push(q.sortBy + " " + direction);
  }
  if (q.preferCity !== undefined) {
    order.push("(LOWER(TRIM(L_City)) = ?) DESC");
    orderValues.push(city(q.preferCity).toLowerCase());
  }
  if (q.prefer !== undefined) {
    const preferences = q.prefer.split(",");
    requireValid(new Set(preferences).size === preferences.length, "Repeated preference");
    for (const pref of preferences) {
      requireValid(Object.hasOwn(ranks, pref), "Invalid preference");
      order.push(ranks[pref]);
    }
  }
  order.push("L_ListingID ASC");
  const from = "FROM rets_property" + (clauses.length ? " WHERE " + clauses.join(" AND ") : "");
  // Limit and offset are bounded integers. Keep them literal for mysql2 compatibility.
  return {
    count: ["SELECT COUNT(*) AS total " + from, values],
    data: [`SELECT L_ListingID, L_Address, L_City, L_State, L_Zip, L_SystemPrice, L_Keyword2,
      LM_Dec_3, LM_Int2_3, L_Photos, LMD_MP_Latitude, LMD_MP_Longitude, YearBuilt,
      LotSizeAcres, L_Type_, GarageYN, StandardStatus ${from}
      ORDER BY ${order.join(", ")} LIMIT ${limit} OFFSET ${offset}`, [...values, ...orderValues]],
    limit, offset,
  };
}
module.exports = { search, InvalidFilter, types, statuses, sorts, numeric, ranks };
