import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, NavLink, Route, Routes } from "react-router-dom";
import { api, refreshSession, setSignedOutHandler, setWorkspace, signOut, type Me } from "./api/client";
import { UploadProvider } from "./hooks/useUploads";
import { DocumentDetail } from "./pages/DocumentDetail";
import { Documents } from "./pages/Documents";
import { Login } from "./pages/Login";
import { Search } from "./pages/Search";
import { Upload } from "./pages/Upload";

const queryClient = new QueryClient({ defaultOptions: { queries: { retry: 1 } } });

function Workspace({ onSignOut }: { onSignOut: () => void }) {
  const me = useQuery({ queryKey: ["me"], queryFn: () => api<Me>("/v1/auth/me") });
  const [selected, setSelected] = useState<string | null>(null);
  if (me.isError) return <p className="shell error">{me.error.message}</p>;
  if (!me.data) return <p className="shell muted">Loading…</p>;
  const workspaces = me.data.workspaces;
  const current = workspaces.find((w) => w.id === selected) ?? workspaces[0];
  setWorkspace(current?.id ?? null);
  const canEdit = current?.role !== "viewer";

  return (
    <BrowserRouter>
      <nav>
        <strong>DocFlow</strong>
        <NavLink to="/" end>Documents</NavLink>
        {canEdit && <NavLink to="/upload">Upload</NavLink>}
        <NavLink to="/search">Search</NavLink>
        <span className="spacer" />
        {workspaces.length > 1 && (
          <select
            aria-label="Workspace"
            value={current?.id}
            onChange={(e) => {
              setSelected(e.target.value);
              setWorkspace(e.target.value);
              void queryClient.resetQueries({ predicate: (q) => q.queryKey[0] !== "me" });
            }}
          >
            {workspaces.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
          </select>
        )}
        <span className="muted">{me.data.user.email}</span>
        <button className="link" onClick={onSignOut}>Sign out</button>
      </nav>
      {/* Keyed by workspace so no page keeps another workspace's state. */}
      <UploadProvider key={current?.id}>
        <main className="shell">
          <Routes>
            <Route path="/" element={<Documents canEdit={canEdit} />} />
            <Route path="/documents/:id" element={<DocumentDetail />} />
            <Route path="/upload" element={<Upload />} />
            <Route path="/search" element={<Search />} />
            <Route path="*" element={<p>Page not found.</p>} />
          </Routes>
        </main>
      </UploadProvider>
    </BrowserRouter>
  );
}

export default function App() {
  const [signedIn, setSignedIn] = useState<boolean | null>(null);

  const leave = useCallback(() => {
    queryClient.clear();
    setSignedIn(false);
  }, []);

  useEffect(() => {
    setSignedOutHandler(leave);
    // A valid refresh cookie restores the session after a reload.
    refreshSession()
      .then((session) => setSignedIn(session !== null))
      .catch(() => setSignedIn(false));
  }, [leave]);

  if (signedIn === null) return <p className="shell muted">Loading…</p>;
  if (!signedIn) return <Login onSignedIn={() => setSignedIn(true)} />;
  return (
    <QueryClientProvider client={queryClient}>
      <Workspace onSignOut={() => void signOut().then(leave)} />
    </QueryClientProvider>
  );
}
