"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

type Props = {
  projectId: string;
  idea: string;
  /** Show a text button instead of the compact card action. */
  variant?: "card" | "button";
  /** Disable while the project still has queued/running work. */
  disabled?: boolean;
  disabledReason?: string;
  /** Navigate home after deleting (used on the project detail page). */
  redirectToHome?: boolean;
};

export function DeleteProjectButton({
  projectId,
  idea,
  variant = "card",
  disabled = false,
  disabledReason,
  redirectToHome = false,
}: Props) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !busy) setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, busy]);

  async function remove() {
    setBusy(true);
    setError("");
    try {
      const res = await fetch(`/api/projects/${encodeURIComponent(projectId)}`, {
        method: "DELETE",
      });
      const raw = (await res.json().catch(() => ({}))) as { error?: string };
      if (!res.ok) throw new Error(raw?.error || "Không xoá được dự án.");
      setOpen(false);
      if (redirectToHome) router.push("/");
      else router.refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : String(caught));
    } finally {
      setBusy(false);
    }
  }

  const triggerClass =
    variant === "card" ? "btn btn-ghost btn-sm project-delete" : "btn btn-ghost btn-sm";

  return (
    <>
      <button
        type="button"
        className={triggerClass}
        onClick={(event) => {
          event.preventDefault();
          event.stopPropagation();
          setOpen(true);
        }}
        disabled={disabled}
        title={disabled ? disabledReason || "Không thể xoá khi dự án đang chạy" : "Xoá dự án"}
        aria-label="Xoá dự án"
      >
        Xoá
      </button>

      {open
        ? createPortal(
            <div
              className="modal-backdrop"
              role="presentation"
              onMouseDown={(event) => {
                if (event.target === event.currentTarget && !busy) setOpen(false);
              }}
            >
              <div
                className="modal card card-pad"
                role="dialog"
                aria-modal="true"
                aria-labelledby="delete-project-title"
              >
                <h3 id="delete-project-title" style={{ margin: 0 }}>
                  Xoá dự án này?
                </h3>
                <p className="modal-idea">{idea}</p>
                <div className="alert warn" style={{ margin: 0 }}>
                  <div>
                    Toàn bộ kế hoạch, video đã tạo và video đã duyệt của dự án sẽ bị xoá vĩnh viễn.
                    Không thể hoàn tác.
                  </div>
                </div>
                {error ? (
                  <div className="alert" role="alert" style={{ margin: 0 }}>
                    <div style={{ whiteSpace: "pre-wrap" }}>{error}</div>
                  </div>
                ) : null}
                <div className="modal-actions">
                  <button
                    type="button"
                    className="btn btn-ghost"
                    onClick={() => setOpen(false)}
                    disabled={busy}
                    autoFocus
                  >
                    Huỷ
                  </button>
                  <button
                    type="button"
                    className="btn btn-danger"
                    onClick={() => void remove()}
                    disabled={busy}
                  >
                    {busy ? <span className="spinner" /> : null}
                    {busy ? "Đang xoá…" : "Xoá vĩnh viễn"}
                  </button>
                </div>
              </div>
            </div>,
            document.body,
          )
        : null}
    </>
  );
}
