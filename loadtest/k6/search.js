// Search latency scenario (Phase 9). Run: k6 run loadtest/k6/search.js
// Until search exists this hits /readyz so the pipeline can be exercised end to end.
import http from "k6/http";
import { check } from "k6";

const BASE_URL = __ENV.BASE_URL || "http://localhost:8000";

export const options = {
  scenarios: {
    steady: {
      executor: "constant-arrival-rate",
      rate: 50,
      timeUnit: "1s",
      duration: "1m",
      preAllocatedVUs: 50,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<300"],
  },
};

export default function () {
  const res = http.get(`${BASE_URL}/readyz`);
  check(res, { "status is 200": (r) => r.status === 200 });
}
