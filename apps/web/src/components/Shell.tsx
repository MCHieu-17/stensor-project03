"use client";

import { FolderKanban, LayoutTemplate, LogOut, Menu, Mic } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { Brand } from "@/components/app/Brand";
import { Notice } from "@/components/app/Notice";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { Skeleton } from "@/components/ui/skeleton";
import { api, API } from "@/lib/api";
import { cn } from "@/lib/utils";

/** Department roles from /auth/me, e.g. `{ marketing: ["member", "reviewer"] }` (`*` = superuser). */
type Roles = Record<string, string[]>;

const NAV = [
  { href: "/", label: "Dự án", Icon: FolderKanban },
  { href: "/voices", label: "Giọng đọc", Icon: Mic },
  { href: "/formats", label: "Mẫu & luật", Icon: LayoutTemplate },
] as const;

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav aria-label="Điều hướng chính" className="grid gap-0.5">
      {NAV.map(({ href, label, Icon }) => {
        const active = href === "/" ? pathname === "/" || pathname.startsWith("/p/") : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-ui font-medium transition-colors pointer-coarse:py-3",
              active ? "bg-primary text-primary-foreground" : "text-sidebar-muted hover:bg-sidebar-hover hover:text-sidebar-foreground",
            )}
          >
            <Icon className="size-4" aria-hidden />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

function UserBox({ user, onLogout }: { user: string; onLogout: () => void }) {
  return (
    <div className="flex items-center gap-2 border-t border-sidebar-border pt-3 text-sidebar-foreground">
      <div className="min-w-0 flex-1 truncate px-2 text-ui font-medium" title={user}>
        {user}
      </div>
      <Button variant="ghost" size="sm" className="text-sidebar-muted hover:bg-sidebar-hover hover:text-sidebar-foreground" onClick={onLogout}>
        <LogOut aria-hidden />
        Đăng xuất
      </Button>
    </div>
  );
}

/** Khung cho màn hình đã đăng nhập (đặt ở layout nhóm `(app)`): kiểm tra phiên một lần, thanh bên trái (thanh trên + ngăn kéo ở màn hình nhỏ). */
export function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<string | null>(null);
  const [roles, setRoles] = useState<Roles>({});
  const [menuOpen, setMenuOpen] = useState(false);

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
      <div className="mx-auto grid max-w-3xl gap-3 px-6 py-10" aria-busy="true" aria-label="Đang kiểm tra phiên đăng nhập">
        <Skeleton className="h-8 w-48" />
        <Skeleton className="h-40 w-full" />
      </div>
    );
  }

  return (
    <div className="min-h-dvh lg:pl-58">
      <a
        href="#main"
        className="sr-only z-50 rounded-md bg-surface px-3 py-2 text-ui font-medium text-primary shadow-pop focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
      >
        Bỏ qua điều hướng
      </a>
      <aside className="fixed inset-y-0 left-0 hidden w-58 flex-col gap-6 bg-sidebar p-4 lg:flex">
        <Brand onDark />
        <div className="flex-1">
          <NavLinks />
        </div>
        <UserBox user={user} onLogout={logout} />
      </aside>

      <header className="sticky top-0 z-30 flex items-center justify-between bg-sidebar px-4 py-2.5 lg:hidden">
        <Brand onDark />
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Mở menu" className="text-sidebar-foreground hover:bg-sidebar-hover">
              <Menu />
            </Button>
          </SheetTrigger>
          <SheetContent
            side="left"
            className="max-w-72 border-sidebar-border bg-sidebar text-sidebar-foreground [&>button]:text-sidebar-muted [&>button:hover]:bg-sidebar-hover [&>button:hover]:text-sidebar-foreground"
          >
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <SheetDescription className="sr-only">Chuyển giữa các mục của ứng dụng</SheetDescription>
            <Brand onDark />
            <div className="flex-1">
              <NavLinks onNavigate={() => setMenuOpen(false)} />
            </div>
            <UserBox user={user} onLogout={logout} />
          </SheetContent>
        </Sheet>
      </header>

      <main id="main" tabIndex={-1} className="px-4 py-6 focus-visible:outline-none sm:px-6 sm:py-8 lg:px-10 lg:py-10">
        {!canUseMarketing && (
          <Notice tone="warn" title="Chưa có quyền phòng Marketing" className="mb-6 max-w-180">
            Tài khoản <strong>{user}</strong> chưa được cấp quyền. Hãy liên hệ quản trị viên để được thêm vào phòng Marketing.
          </Notice>
        )}
        {children}
      </main>
    </div>
  );
}
