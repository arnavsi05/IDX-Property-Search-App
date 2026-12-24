// Preserve the normal build and disable external maps in the synthetic UI.
process.env.BUILD_PATH = "demo-build";
process.env.REACT_APP_GOOGLE_MAPS_API_KEY = "";
require("react-scripts/scripts/build");
