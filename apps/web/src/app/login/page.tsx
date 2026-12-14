"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { api, API } from "@/lib/api";

export default function LoginPage() {
  const router = useRouter();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(`${API}/auth/login`, { body: { username, password } });
      const next = new URLSearchParams(window.location.search).get("next");
      router.replace(next && next.startsWith("/") && !next.startsWith("//") ? next : "/");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
      setBusy(false);
    }
  }

  return (
    <div className="shell" style={{ maxWidth: 420 }}>
      <header className="topbar">
        <span className="brand">
          <strong>stensor</strong>
          <span>studio</span>
        </span>
      </header>
      <form className="card card-pad idea-form" onSubmit={submit}>
        <h2>Đăng nhập</h2>
        <label className="field-label" htmlFor="username">
          Tên đăng nhập
        </label>
        <input
          id="username"
          className="input"
          autoComplete="username"
          value={username}
          onChange={(event) => setUsername(event.target.value)}
          disabled={busy}
          required
        />
        <label className="field-label" htmlFor="password">
          Mật khẩu
        </label>
        <input
          id="password"
          className="input"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          disabled={busy}
          required
        />
        {error ? <div className="alert">{error}</div> : null}
        <button className="btn btn-primary" type="submit" disabled={busy}>
          {busy ? "Đang đăng nhập…" : "Đăng nhập"}
        </button>
      </form>
    </div>
  );
}
