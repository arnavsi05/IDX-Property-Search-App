if (process.env.IDX_DEMO !== "1") require("dotenv").config();

const express = require("express");
const cors = require("cors");
const pool = require("./db/pool");
const propertiesRouter = require("./routes/properties");

const app = express();
const PORT = process.env.PORT || 5000;

if (!pool.synthetic) app.use(cors());
app.use(express.json());

app.use((req, res, next) => {
  const start = Date.now();

  res.on("finish", () => {
    const duration = Date.now() - start;
    console.log(JSON.stringify({
      route: req.route?.path, status: res.statusCode, duration,
      requestId: /^[a-f0-9]{32}$/.test(req.get("x-request-id")) ? req.get("x-request-id") : undefined,
    }));
  });

  next();
});

app.use("/api/properties", propertiesRouter);

app.get("/api/health", async (req, res) => {
  try {
    await pool.query("SELECT 1");

    res.status(200).json({
      status: "ok",
      database: "connected",
    });
  } catch (error) {
    console.error("Database health check failed:", error.code);

    res.status(500).json({
      status: "error",
      database: "disconnected",
      message: "Unable to connect to the database",
    });
  }
});

if (pool.synthetic) require("./demo-ui")(app);

app.listen(PORT, pool.synthetic ? "127.0.0.1" : undefined, () => {
  console.log(`Server running on http://localhost:${PORT}`);
});