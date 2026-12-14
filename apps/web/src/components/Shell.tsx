"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, API } from "@/lib/api";

/** Page frame for signed-in screens: checks the session, renders the top bar, then the page. */
export function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<string | null>(null);

  useEffect(() => {
    api<{ username: string }>(`${API}/auth/me`)
      .then((me) => setUser(me.username))
      .catch(() => undefined); // api() already redirects to /login on 401
  }, []);

  async function logout() {
    await api(`${API}/auth/logout`, { method: "POST" }).catch(() => undefined);
    router.replace("/login");
  }

  if (!user) {
    return (
      <div className="shell">
        <div className="card card-pad running">
          <span className="spinner" /> Đang kiểm tra phiên đăng nhập…
        </div>
      </div>
    );
  }

  return (
    <div className="shell">
      <header className="topbar">
        <Link href="/" className="brand">
          <strong>stensor</strong>
          <span>studio</span>
        </Link>
        <nav>
          <Link href="/">Dự án</Link>
          <Link href="/formats">Mẫu & luật</Link>
          <Link href="/voices">Giọng đọc</Link>
          <button type="button" className="badge blue" onClick={logout} title="Đăng xuất">
            {user} · Thoát
          </button>
        </nav>
      </header>
      {children}
    </div>
  );
}
