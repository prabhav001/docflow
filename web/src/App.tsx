import { useEffect, useState } from "react";
import { fetchReadiness, type HealthStatus } from "./lib/api";

const LABELS: Record<HealthStatus, string> = {
  checking: "Checking API…",
  ready: "API ready",
  unavailable: "API unavailable",
};

export default function App() {
  const [status, setStatus] = useState<HealthStatus>("checking");

  useEffect(() => {
    const controller = new AbortController();
    fetchReadiness(controller.signal).then(setStatus);
    return () => controller.abort();
  }, []);

  return (
    <main className="shell">
      <h1>DocFlow</h1>
      <p className="tagline">Upload thousands of documents. Search them by keyword or meaning.</p>
      <p className={`status status-${status}`} role="status">
        {LABELS[status]}
      </p>
      {/* Phase 7: login, documents, upload and search pages */}
    </main>
  );
}
