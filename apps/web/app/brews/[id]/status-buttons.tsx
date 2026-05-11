"use client";

import { useFormStatus } from "react-dom";

import { Button, type ButtonProps } from "@/components/ui/button";
import {
  brewStatusLabel,
  type BrewStatus,
} from "@/lib/brews";

import { transitionBrewStatusAction } from "./actions";

type Props = {
  brewId: number;
  current: BrewStatus;
  allowed: BrewStatus[];
};

function variantFor(status: BrewStatus): ButtonProps["variant"] {
  if (status === "abandoned") return "destructive";
  if (status === "completed") return "default";
  return "default";
}

function TransitionButton({
  label,
  variant,
}: {
  label: string;
  variant: ButtonProps["variant"];
}) {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" disabled={pending} variant={variant} size="sm">
      {pending ? "Working..." : label}
    </Button>
  );
}

export function StatusButtons({ brewId, current, allowed }: Props) {
  if (allowed.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        {brewStatusLabel(current)} &mdash; this brew is locked. No further
        transitions.
      </p>
    );
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      {allowed.map((next) => {
        const action = transitionBrewStatusAction.bind(null, brewId, next);
        return (
          <form key={next} action={action}>
            <TransitionButton
              label={`Mark ${brewStatusLabel(next).toLowerCase()}`}
              variant={variantFor(next)}
            />
          </form>
        );
      })}
    </div>
  );
}
