"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { BackendPendingBanner } from "@/components/shared/status-states";
import { ROUTES } from "@/lib/constants";

function ResetPasswordForm() {
  const searchParams = useSearchParams();
  const token = searchParams.get("token");

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Reset Password</CardTitle>
        <CardDescription>Choose a new password for your account.</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <BackendPendingBanner
          feature="Password reset confirmation"
          message="POST /auth/reset-password is not implemented on the backend yet. This form is wired to the expected API contract but cannot submit until the endpoint is available."
        />
        <Alert>
          <AlertTitle>Backend dependency</AlertTitle>
          <AlertDescription>
            Requires <code className="text-xs">POST /auth/reset-password</code> with{" "}
            <code className="text-xs">{`{ "token": "...", "password": "..." }`}</code>. No such
            route exists today.
            {token && (
              <span className="mt-2 block text-xs text-muted-foreground">
                Reset token detected in URL — will be sent to the API once available.
              </span>
            )}
          </AlertDescription>
        </Alert>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="password">New Password</Label>
            <Input id="password" type="password" required minLength={8} disabled />
          </div>
          <div className="space-y-2">
            <Label htmlFor="confirmPassword">Confirm Password</Label>
            <Input id="confirmPassword" type="password" required minLength={8} disabled />
          </div>
          <Button type="submit" className="w-full" disabled>
            Reset Password
          </Button>
        </form>
        <p className="text-center text-sm text-muted-foreground">
          <Link href={ROUTES.LOGIN} className="text-primary hover:underline">
            Back to sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense fallback={<div className="text-center text-sm text-muted-foreground">Loading...</div>}>
      <ResetPasswordForm />
    </Suspense>
  );
}
