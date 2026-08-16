import Link from "next/link";
import { APP_NAME } from "@/lib/constants";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-muted/30 p-4">
      <div className="mb-8 text-center">
        <Link href="/" className="text-2xl font-bold text-primary">
          {APP_NAME}
        </Link>
      </div>
      <div className="w-full max-w-md">{children}</div>
    </div>
  );
}
