import Link from "next/link";
import { EmptyState } from "@/components/app/EmptyState";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh items-center justify-center px-4">
      <EmptyState title="Không tìm thấy trang này">
        <Link href="/" className="font-medium text-primary underline underline-offset-4">
          Về danh sách dự án
        </Link>
      </EmptyState>
    </main>
  );
}
