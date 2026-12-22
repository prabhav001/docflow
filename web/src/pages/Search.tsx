import { useQuery } from "@tanstack/react-query";
import { Link, useSearchParams } from "react-router-dom";
import { api, type SearchMode, type SearchResponse } from "../api/client";
import { Snippet } from "../components/Snippet";

const MODES: SearchMode[] = ["hybrid", "keyword", "semantic"];

export function Search() {
  const [params, setParams] = useSearchParams();
  const q = params.get("q") ?? "";
  const mode = MODES.find((m) => m === params.get("mode")) ?? "hybrid";
  const query = useQuery({
    queryKey: ["search", q, mode],
    queryFn: () => api<SearchResponse>(`/v1/search?${new URLSearchParams({ q, mode })}`),
    enabled: q.length > 0,
  });

  return (
    <section>
      <h2>Search</h2>
      <form
        className="row search"
        onSubmit={(e) => {
          e.preventDefault();
          const value = String(new FormData(e.currentTarget).get("q")).trim();
          setParams({ q: value, mode });
        }}
      >
        <input key={q} name="q" defaultValue={q} placeholder="Ask in your own words" required />
        <button type="submit">Search</button>
      </form>
      <div className="modes" role="radiogroup" aria-label="Search mode">
        {MODES.map((m) => (
          <label key={m}>
            <input type="radio" checked={mode === m} onChange={() => setParams({ q, mode: m })} />
            {m}
          </label>
        ))}
      </div>
      {query.isError && <p className="error">{query.error.message}</p>}
      {query.isFetching && <p className="muted">Searching…</p>}
      {query.data?.hits.length === 0 && <p className="muted">No matches.</p>}
      <ol className="hits">
        {query.data?.hits.map((hit, index) => (
          <li key={index} className="card">
            <div className="row">
              <Link to={`/documents/${hit.document_id}`}>{hit.filename}</Link>
              <span className="muted">page {hit.page}</span>
            </div>
            <Snippet parts={hit.snippet} />
          </li>
        ))}
      </ol>
    </section>
  );
}
