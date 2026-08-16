import { AlertCircle, Construction } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";

interface BackendPendingBannerProps {
  feature: string;
  message?: string;
}

export function BackendPendingBanner({ feature, message }: BackendPendingBannerProps) {
  return (
    <Alert className="border-amber-200 bg-amber-50 text-amber-950 dark:border-amber-900 dark:bg-amber-950/30 dark:text-amber-100">
      <Construction className="h-4 w-4" />
      <AlertTitle>{feature} awaiting backend implementation</AlertTitle>
      <AlertDescription>
        {message ??
          "The frontend is wired to the API contract, but the backend endpoint currently returns a placeholder response. This section will populate automatically once the backend is implemented."}
      </AlertDescription>
    </Alert>
  );
}

interface ErrorStateProps {
  title?: string;
  message: string;
  onRetry?: () => void;
}

export function ErrorState({ title = "Something went wrong", message, onRetry }: ErrorStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-lg border border-destructive/30 bg-destructive/5 p-12 text-center">
      <AlertCircle className="h-10 w-10 text-destructive" />
      <h3 className="mt-4 text-lg font-semibold">{title}</h3>
      <p className="mt-2 max-w-md text-sm text-muted-foreground">{message}</p>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-6 text-sm font-medium text-primary hover:underline"
        >
          Try again
        </button>
      )}
    </div>
  );
}

export function LoadingState({ message = "Loading..." }: { message?: string }) {
  return (
    <div className="flex items-center justify-center p-12 text-sm text-muted-foreground">
      {message}
    </div>
  );
}
