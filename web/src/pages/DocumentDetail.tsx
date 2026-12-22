import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router-dom";
import { api, type DocumentDetail as Detail } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { describeError, formatBytes, formatTime } from "../lib/format";

export function DocumentDetail() {
  const { id } = useParams();
  const query = useQuery({
    queryKey: ["documents", "detail", id],
    queryFn: () => api<Detail>(`/v1/documents/${id}`),
    refetchInterval: (q) =>
      ["QUEUED", "PROCESSING"].includes(q.state.data?.status ?? "") ? 3000 : false,
  });
  if (query.isError) return <p className="error">{query.error.message}</p>;
  if (!query.data) return <p className="muted">Loading…</p>;
  const d = query.data;

  return (
    <section>
      <h2>{d.filename}</h2>
      <p>
        <StatusBadge status={d.status} /> {describeError(d.error_code)}
      </p>
      <p className="muted">
        {formatBytes(d.size_bytes)} · {d.page_count ?? "–"} pages · added {formatTime(d.created_at)}
      </p>
      <h3>Processing attempts</h3>
      {d.history.length === 0 ? (
        <p className="muted">Not picked up yet.</p>
      ) : (
        <table>
          <thead>
            <tr><th>#</th><th>Worker</th><th>Started</th><th>Finished</th><th>Outcome</th></tr>
          </thead>
          <tbody>
            {d.history.map((a, index) => (
              <tr key={index}>
                <td>{a.attempt}</td>
                <td>{a.worker_id}</td>
                <td>{formatTime(a.started_at)}</td>
                <td>{formatTime(a.finished_at)}</td>
                <td title={a.error ?? ""}>{a.outcome ?? "running"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  );
}
