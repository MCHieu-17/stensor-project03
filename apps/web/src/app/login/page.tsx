"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { Brand } from "@/components/app/Brand";
import { Notice } from "@/components/app/Notice";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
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
    <main className="flex min-h-dvh items-center justify-center px-4">
      <div className="w-full max-w-sm">
        <div className="mb-6">
          <Brand size={36} />
        </div>
        <Card>
          <form className="grid gap-4 p-6" onSubmit={submit}>
            <div>
              <h1 className="text-heading font-semibold">Đăng nhập</h1>
              <p className="mt-1 text-ui text-muted-foreground">Dùng tài khoản do quản trị cấp.</p>
            </div>
            <Field label="Tên đăng nhập">
              {(p) => (
                <Input
                  {...p}
                  autoComplete="username"
                  value={username}
                  onChange={(event) => setUsername(event.target.value)}
                  disabled={busy}
                  required
                />
              )}
            </Field>
            <Field label="Mật khẩu">
              {(p) => (
                <Input
                  {...p}
                  type="password"
                  autoComplete="current-password"
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  disabled={busy}
                  required
                />
              )}
            </Field>
            {error ? <Notice tone="danger">{error}</Notice> : null}
            <Button variant="primary" size="lg" type="submit" loading={busy}>
              {busy ? "Đang đăng nhập…" : "Đăng nhập"}
            </Button>
          </form>
        </Card>
      </div>
    </main>
  );
}
