// Search latency at a constant arrival rate.
//   make seed && k6 run loadtest/k6/search.js
// Env: BASE_URL, RATE (req/s, default 50), DURATION (default 5m).
import http from "k6/http";
import { check } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";
const QUERIES = [
  "annual leave", "travel expenses", "incident response", "warranty", "invoice",
  "how many vacation days can I roll over", "undo a bad release", "ERR-5031",
  "compressor bearing", "why are customers cancelling",
];

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: Number(__ENV.RATE || 50),
      timeUnit: "1s",
      duration: __ENV.DURATION || "5m",
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: { http_req_failed: ["rate<0.01"], http_req_duration: ["p(95)<300"] },
  summaryTrendStats: ["avg", "p(50)", "p(95)", "p(99)", "max"],
};

export function setup() {
  const res = http.post(
    `${BASE_URL}/v1/auth/login`,
    JSON.stringify({ email: "demo@docflow.dev", password: "demo-password" }),
    { headers: { "Content-Type": "application/json" } },
  );
  if (res.status !== 200) throw new Error("run `make seed` first");
  return { token: res.json("access_token") };
}

export default function (data) {
  const q = encodeURIComponent(QUERIES[Math.floor(Math.random() * QUERIES.length)]);
  const res = http.get(`${BASE_URL}/v1/search?q=${q}`, {
    headers: { Authorization: `Bearer ${data.token}` },
    tags: { name: "search" },
  });
  check(res, { "status is 200": (r) => r.status === 200 });
}
