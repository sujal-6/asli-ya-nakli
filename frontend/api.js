// Where the page sends requests.
// - Deployed: the ApiUrl from config.js.
// - Opened from localhost (dev/mock_server.py serves page and fake API together): same origin.
// - Override for testing: add ?api=https://your-function-url to the page address.
import { API_URL } from "./config.js";

function pick() {
  const q = new URLSearchParams(location.search).get("api");
  if (q && /^https:\/\//.test(q)) return q;
  if (["localhost", "127.0.0.1"].includes(location.hostname)) return "";
  return API_URL;
}
export const BASE = pick().replace(/\/+$/, ""); // tolerate a trailing slash
