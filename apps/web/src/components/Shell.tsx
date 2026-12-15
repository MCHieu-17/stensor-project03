"use client";

import { FolderKanban, LayoutTemplate, LogOut, Menu, Mic } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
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

function Brand() {
  return (
    <Link href="/" className="flex items-center gap-2 px-2 text-[17px] font-bold tracking-tight">
      <span className="flex size-7 items-center justify-center rounded-md bg-primary text-sm text-primary-foreground">
        s
      </span>
      stensor <span className="font-normal text-muted-foreground">studio</span>
    </Link>
  );
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <nav className="grid gap-0.5">
      {NAV.map(({ href, label, Icon }) => {
        const active = href === "/" ? pathname === "/" || pathname.startsWith("/p/") : pathname.startsWith(href);
        return (
          <Link
            key={href}
            href={href}
            onClick={onNavigate}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-semibold transition-colors",
              active ? "bg-primary-soft text-primary" : "text-muted-foreground hover:bg-muted hover:text-foreground",
            )}
          >
            <Icon className="size-4" />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}

function UserBox({ user, onLogout }: { user: string; onLogout: () => void }) {
  return (
    <div className="flex items-center gap-2 border-t border-border pt-3">
      <div className="min-w-0 flex-1 truncate px-2 text-sm font-semibold" title={user}>
        {user}
      </div>
      <Button variant="ghost" size="sm" onClick={onLogout} aria-label="Đăng xuất">
        <LogOut />
        Đăng xuất
      </Button>
    </div>
  );
}

/** Khung trang cho màn hình đã đăng nhập: kiểm tra phiên, sidebar trái (thanh trên + ngăn kéo ở màn hình nhỏ). */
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
    <div className="min-h-dvh lg:pl-60">
      <aside className="fixed inset-y-0 left-0 hidden w-60 flex-col gap-6 border-r border-border bg-surface p-4 lg:flex">
        <Brand />
        <div className="flex-1">
          <NavLinks />
        </div>
        <UserBox user={user} onLogout={logout} />
      </aside>

      <header className="sticky top-0 z-30 flex items-center justify-between border-b border-border bg-surface px-4 py-2.5 lg:hidden">
        <Brand />
        <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
          <SheetTrigger asChild>
            <Button variant="ghost" size="icon" aria-label="Mở menu">
              <Menu />
            </Button>
          </SheetTrigger>
          <SheetContent side="left" className="max-w-72">
            <SheetTitle className="sr-only">Menu</SheetTitle>
            <SheetDescription className="sr-only">Chuyển giữa các mục của ứng dụng</SheetDescription>
            <Brand />
            <div className="flex-1">
              <NavLinks onNavigate={() => setMenuOpen(false)} />
            </div>
            <UserBox user={user} onLogout={logout} />
          </SheetContent>
        </Sheet>
      </header>

      <main className="mx-auto w-full max-w-5xl px-4 py-6 sm:px-6 sm:py-8">
        {!canUseMarketing && (
          <Notice tone="warn" title="Chưa có quyền phòng Marketing" className="mb-6">
            Tài khoản <strong>{user}</strong> chưa được cấp quyền. Nhờ quản trị chạy{" "}
            <code className="rounded bg-muted px-1.5 py-0.5 text-[13px]">
              python manage.py grant_role {user} marketing member
            </code>
            .
          </Notice>
        )}
        {children}
      </main>
    </div>
  );
}
