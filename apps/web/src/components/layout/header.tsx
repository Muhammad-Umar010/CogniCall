"use client";

export function Header() {
  return (
    <header className="flex h-16 items-center justify-between border-b bg-card px-6">
      <div />
      <div className="flex items-center gap-4">
        {/* TODO: User menu, notifications, tenant switcher */}
        <span className="text-sm text-muted-foreground">Account</span>
      </div>
    </header>
  );
}
