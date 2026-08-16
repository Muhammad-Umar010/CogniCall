"use client";

import Link from "next/link";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { BackendPendingBanner } from "@/components/shared/status-states";
import { ROUTES } from "@/lib/constants";

export default function ForgotPasswordPage() {
  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Forgot Password</CardTitle>
        <CardDescription>
          Enter your email and we&apos;ll send you a reset link when the backend is available.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <BackendPendingBanner
          feature="Password reset"
          message="POST /auth/forgot-password is not implemented on the backend yet. This form is wired to the expected API contract but cannot submit until the endpoint is available."
        />
        <Alert>
          <AlertTitle>Backend dependency</AlertTitle>
          <AlertDescription>
            Requires <code className="text-xs">POST /auth/forgot-password</code> with{" "}
            <code className="text-xs">{`{ "email": "user@example.com" }`}</code>. No such route
            exists today.
          </AlertDescription>
        </Alert>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" placeholder="you@company.com" required disabled />
          </div>
          <Button type="submit" className="w-full" disabled>
            Send Reset Link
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
