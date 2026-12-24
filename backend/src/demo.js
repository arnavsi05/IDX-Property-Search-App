// Never read dotenv in the demo.
process.env.IDX_DEMO = "1";
process.env.PORT = process.env.DEMO_PORT || "5051";
require("./server");
