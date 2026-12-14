"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, API } from "@/lib/api";

/** Department roles from /auth/me, e.g. `{ marketing: ["member", "reviewer"] }` (`*` = superuser). */
type Roles = Record<string, string[]>;

/** Page frame for signed-in screens: checks the session, renders the top bar, then the page. */
export function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<string | null>(null);
  const [roles, setRoles] = useState<Roles>({});

  useEffect(() => {
    api<{ username: string; roles?: Roles }>(`${API}/auth/me`)
      .then((me) => {
        setUser(me.username);
        setRoles(me.roles ?? {});
      })
      .catch(() => undefined); // api() already redirects to /login on 401
  }, []);

  const canUseMarketing = Boolean(roles["*"] || roles.marketing);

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
      {!canUseMarketing && (
        <div className="alert warn">
          Tài khoản <strong>{user}</strong> chưa được cấp quyền phòng Marketing. Nhờ quản trị chạy{" "}
          <span className="mono">python manage.py grant_role {user} marketing member</span>.
        </div>
      )}
      {children}
    </div>
  );
}
