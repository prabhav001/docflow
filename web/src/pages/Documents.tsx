import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, type DocumentPage, type DocumentStatus } from "../api/client";
import { StatusBadge } from "../components/StatusBadge";
import { describeError, formatBytes, formatTime } from "../lib/format";

const IN_PROGRESS: DocumentStatus[] = ["QUEUED", "PROCESSING"];
const STATUSES: DocumentStatus[] = ["PENDING_UPLOAD", ...IN_PROGRESS, "READY", "FAILED"];

export function Documents({ canEdit }: { canEdit: boolean }) {
  const [status, setStatus] = useState("");
  const queryClient = useQueryClient();
  const query = useInfiniteQuery({
    queryKey: ["documents", status],
    queryFn: ({ pageParam }) => {
      const params = new URLSearchParams({ limit: "25" });
      if (status) params.set("status", status);
      if (pageParam) params.set("cursor", pageParam);
      return api<DocumentPage>(`/v1/documents?${params}`);
    },
    initialPageParam: "",
    getNextPageParam: (page) => page.next_cursor ?? undefined,
    // Poll only while something is still being processed.
    refetchInterval: (q) =>
      q.state.data?.pages.some((p) => p.items.some((d) => IN_PROGRESS.includes(d.status)))
        ? 3000
        : false,
  });
  const action = useMutation({
    mutationFn: ({ id, method }: { id: string; method: "DELETE" | "POST" }) =>
      api<void>(`/v1/documents/${id}${method === "POST" ? "/retry" : ""}`, { method }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["documents"] }),
  });
  const documents = query.data?.pages.flatMap((p) => p.items) ?? [];

  return (
    <section>
      <header className="row">
        <h2>Documents</h2>
        <select value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status">
          <option value="">All statuses</option>
          {STATUSES.map((s) => (
            <option key={s} value={s}>{s.replace("_", " ").toLowerCase()}</option>
          ))}
        </select>
      </header>
      {query.isError && <p className="error">{query.error.message}</p>}
      {action.isError && <p className="error">{action.error.message}</p>}
      {query.isSuccess && documents.length === 0 && (
        <p className="muted">No documents yet. <Link to="/upload">Upload some</Link>.</p>
      )}
      {documents.length > 0 && (
        <table>
          <thead>
            <tr><th>Name</th><th>Status</th><th>Pages</th><th>Size</th><th>Added</th><th /></tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.id}>
                <td><Link to={`/documents/${d.id}`}>{d.filename}</Link></td>
                <td>
                  <StatusBadge status={d.status} />
                  {d.error_code && <span className="error"> {describeError(d.error_code)}</span>}
                </td>
                <td>{d.page_count ?? "–"}</td>
                <td>{formatBytes(d.size_bytes)}</td>
                <td>{formatTime(d.created_at)}</td>
                <td className="actions">
                  {canEdit && d.status === "FAILED" && (
                    <button onClick={() => action.mutate({ id: d.id, method: "POST" })}>Retry</button>
                  )}
                  {canEdit && (
                    <button
                      className="link"
                      onClick={() =>
                        confirm(`Delete ${d.filename}?`) &&
                        action.mutate({ id: d.id, method: "DELETE" })
                      }
                    >
                      Delete
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {query.hasNextPage && (
        <button onClick={() => query.fetchNextPage()} disabled={query.isFetchingNextPage}>
          Load more
        </button>
      )}
    </section>
  );
}
