import Link from "next/link";
import { Button } from "@/components/ui/button";

export default function HomePage() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-gradient-to-b from-background to-muted p-8">
      <div className="mx-auto max-w-3xl text-center">
        <h1 className="text-5xl font-bold tracking-tight text-foreground">
          CogniCall
        </h1>
        <p className="mt-4 text-xl text-muted-foreground">
          Enterprise AI Voice Workforce Platform
        </p>
        <p className="mt-2 text-muted-foreground">
          Deploy, manage, and monitor AI voice agents at scale.
        </p>
        <div className="mt-8 flex justify-center gap-4">
          <Button asChild size="lg">
            <Link href="/login">Sign In</Link>
          </Button>
          <Button asChild variant="outline" size="lg">
            <Link href="/register">Get Started</Link>
          </Button>
        </div>
      </div>
    </main>
  );
}
