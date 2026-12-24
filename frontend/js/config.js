// Where the FastAPI backend lives. Edit API_BASE_URL if you deploy the API somewhere else, e.g.
//   API_BASE_URL: "https://api.your-domain.com"
// Default: when this page is served by FastAPI itself (port 8000) use the same origin, otherwise assume the API
// runs on port 8000 of the same host (e.g. frontend on http://localhost:5500).
window.APP_CONFIG = {
  API_BASE_URL: location.port === "8000" ? "" : location.protocol + "//" + (location.hostname || "localhost") + ":8000",
};
