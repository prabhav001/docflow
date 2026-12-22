import { useState, type FormEvent } from "react";
import { signIn, type TokenResponse } from "../api/client";

export function Login({ onSignedIn }: { onSignedIn: (session: TokenResponse) => void }) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      onSignedIn(await signIn(mode, String(data.get("email")), String(data.get("password"))));
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <main className="shell narrow">
      <h1>DocFlow</h1>
      <p className="muted">Upload thousands of documents. Search them by keyword or meaning.</p>
      <form onSubmit={submit} className="card stack">
        <label>
          Email
          <input name="email" type="email" autoComplete="email" required />
        </label>
        <label>
          Password
          <input
            name="password"
            type="password"
            minLength={mode === "register" ? 8 : 1}
            autoComplete={mode === "register" ? "new-password" : "current-password"}
            required
          />
        </label>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="submit" disabled={busy}>
          {mode === "login" ? "Sign in" : "Create account"}
        </button>
        <button
          type="button"
          className="link"
          onClick={() => setMode(mode === "login" ? "register" : "login")}
        >
          {mode === "login" ? "New here? Create an account" : "I already have an account"}
        </button>
      </form>
    </main>
  );
}
