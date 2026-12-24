const express = require("express");
const path = require("node:path");

module.exports = function mountDemo(app) {
  const build = path.resolve(__dirname, "../../frontend/demo-build");
  app.post("/api/agent", async (req, res) => {
    const headers = { "Content-Type": "application/json" };
    if (req.get("X-Session")) headers["X-Session"] = req.get("X-Session");
    try {
      const upstream = await fetch("http://127.0.0.1:5052/api/agent", {
        method: "POST", headers, body: JSON.stringify(req.body),
        redirect: "error", signal: AbortSignal.timeout(125000),
      });
      const session = upstream.headers.get("X-Session");
      if (session) res.set("X-Session", session);
      res.set("Cache-Control", "no-store").status(upstream.status).json(await upstream.json());
    } catch {
      res.status(503).json({ error: "Local agent unavailable" });
    }
  });
  app.use(express.static(build));
  app.get(["/assistant", "/favorites", "/property/:id"], (req, res) =>
    res.sendFile(path.join(build, "index.html")));
};
