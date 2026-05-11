"use client";

import { useFormStatus } from "react-dom";

import { Button } from "@/components/ui/button";

function Submit() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" variant="destructive" disabled={pending}>
      {pending ? "Deleting..." : "Delete brew"}
    </Button>
  );
}

type Props = {
  action: () => Promise<void>;
};

/**
 * Confirm-on-submit wrapper around the bound deleteBrewAction. Lives in a
 * Client Component because Server Components cannot attach event handlers.
 */
export function DeleteBrewButton({ action }: Props) {
  return (
    <form
      action={action}
      onSubmit={(e) => {
        if (!confirm("Delete this brew? This cannot be undone.")) {
          e.preventDefault();
        }
      }}
    >
      <Submit />
    </form>
  );
}
