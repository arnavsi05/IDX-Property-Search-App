const express = require("express");
const pool = require("../db/pool");

const router = express.Router();

function validateListingId(id) {
  if (!id || typeof id !== "string") {
    throw new Error("Listing ID is required");
  }

  const trimmedId = id.trim();

  if (trimmedId.length === 0) {
    throw new Error("Listing ID cannot be empty");
  }

  if (trimmedId.length > 50) {
    throw new Error("Listing ID is too long");
  }

  if (!/^[A-Za-z0-9_-]+$/.test(trimmedId)) {
    throw new Error("Listing ID contains invalid characters");
  }

  return trimmedId;
}

const { search, InvalidFilter, types, statuses, sorts, numeric, ranks } = require("./search");

router.get("/filters", async (req, res) => {
  try {
    const [locations] = await pool.execute(
      "SELECT DISTINCT TRIM(L_City) AS city, TRIM(L_Zip) AS zipcode FROM rets_property " +
      "WHERE L_City IS NOT NULL ORDER BY city, zipcode"
    );
    res.json({ synthetic: !!pool.synthetic, locations, types, statuses, sorts,
      ranges: Object.keys(numeric), preferences: Object.keys(ranks) });
  } catch {
    res.status(500).json({ code: "database_error", error: "Failed to fetch filters" });
  }
});

router.get("/", async (req, res) => {
  try {
    const { limit, offset, count, data } = search(req.query);
    const [countRows] = await pool.execute(...count);
    const [results] = await pool.execute(...data);
    res.json({ total: countRows[0].total, limit, offset, results });
  } catch (error) {
    if (error instanceof InvalidFilter) {
      return res.status(400).json({ code: "invalid_request", error: error.message });
    }
    res.status(500).json({ code: "database_error", error: "Failed to fetch properties" });
  }
});

router.get("/:id/openhouses", async (req, res) => {
  try {
    const listingId = validateListingId(req.params.id);

    const [propertyRows] = await pool.execute(
      `
        SELECT L_ListingID
        FROM rets_property
        WHERE L_ListingID = ?
        LIMIT 1
      `,
      [listingId]
    );

    if (propertyRows.length === 0) {
      return res.status(404).json({
        code: "not_found", error: "Property not found",
      });
    }

    const [openHouses] = await pool.execute(
      `
        SELECT
          L_ListingID,
          OpenHouseDate,
          OH_StartTime,
          OH_EndTime,
          all_data
        FROM rets_openhouse
        WHERE L_ListingID = ?
        ORDER BY OpenHouseDate ASC, OH_StartTime ASC
      `,
      [listingId]
    );

    res.json(openHouses);
  } catch (error) {
    if (error.message.includes("Listing ID")) {
      return res.status(400).json({
        code: "invalid_request", error: error.message,
      });
    }

    console.error("Error fetching open houses :", error.code);

    res.status(500).json({
      code: "database_error", error: "Failed to fetch open houses",
    });
  }
});

router.get("/:id", async (req, res) => {
  try {
    const listingId = validateListingId(req.params.id);

    const [rows] = await pool.execute(
      `
        SELECT
          L_ListingID,
          L_Address,
          L_City,
          L_State,
          L_Zip,
          L_SystemPrice,
          L_Keyword2,
          LM_Dec_3,
          LM_Int2_3,
          L_Photos,
          LMD_MP_Latitude,
          LMD_MP_Longitude,
          L_Remarks,
          YearBuilt,
          LotSizeAcres, L_Type_, GarageYN, StandardStatus
        FROM rets_property
        WHERE L_ListingID = ?
        LIMIT 1
      `,
      [listingId]
    );

    if (rows.length === 0) {
      return res.status(404).json({
        code: "not_found", error: "Property not found",
      });
    }

    res.json(rows[0]);
  } catch (error) {
    if (error.message.includes("Listing ID")) {
      return res.status(400).json({
        code: "invalid_request", error: error.message,
      });
    }

    console.error("Error fetching property detail :", error.code);

    res.status(500).json({
      code: "database_error", error: "Failed to fetch property detail",
    });
  }
});

module.exports = router;