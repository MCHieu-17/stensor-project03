"use client";

import { Toaster as Sonner } from "sonner";

export function Toaster() {
  return (
    <Sonner
      position="bottom-center"
      toastOptions={{
        classNames: {
          toast: "!rounded-md !border !border-border !bg-surface !text-foreground !shadow-lg !text-ui",
        },
      }}
    />
  );
}
