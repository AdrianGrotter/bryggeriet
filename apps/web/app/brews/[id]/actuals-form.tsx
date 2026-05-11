"use client";

import { useActionState, useState } from "react";
import { useFormStatus } from "react-dom";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type { BrewRead } from "@/lib/brews";

import { updateBrewActualsAction, type ActualsFormState } from "./actions";

function SubmitButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" disabled={pending}>
      {pending ? "Saving..." : "Save actuals"}
    </Button>
  );
}

type Props = {
  brew: BrewRead;
};

export function ActualsForm({ brew }: Props) {
  // The brew-level edit uses PATCH (see actions.ts → serverFetch with
  // method: "PATCH") so only the changed actuals fields are sent on save.
  const boundAction = updateBrewActualsAction.bind(null, brew.id);
  const [state, formAction] = useActionState<ActualsFormState, FormData>(
    boundAction,
    null,
  );

  const [actualOg, setActualOg] = useState(brew.actual_og ?? "");
  const [actualFg, setActualFg] = useState(brew.actual_fg ?? "");
  const [actualAbv, setActualAbv] = useState(brew.actual_abv ?? "");
  const [actualIbu, setActualIbu] = useState(brew.actual_ibu ?? "");
  const [actualEbc, setActualEbc] = useState(brew.actual_ebc ?? "");
  const [actualVolumeL, setActualVolumeL] = useState(brew.actual_volume_l ?? "");
  const [notes, setNotes] = useState(brew.notes ?? "");

  return (
    <form action={formAction} className="space-y-4">
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
        <Field label="Actual OG" id="actual_og">
          <Input
            id="actual_og"
            name="actual_og"
            inputMode="decimal"
            placeholder="1.052"
            value={actualOg}
            onChange={(e) => setActualOg(e.target.value)}
          />
        </Field>
        <Field label="Actual FG" id="actual_fg">
          <Input
            id="actual_fg"
            name="actual_fg"
            inputMode="decimal"
            placeholder="1.010"
            value={actualFg}
            onChange={(e) => setActualFg(e.target.value)}
          />
        </Field>
        <Field label="Actual ABV (%)" id="actual_abv">
          <Input
            id="actual_abv"
            name="actual_abv"
            inputMode="decimal"
            placeholder="5.5"
            value={actualAbv}
            onChange={(e) => setActualAbv(e.target.value)}
          />
        </Field>
        <Field label="Actual IBU" id="actual_ibu">
          <Input
            id="actual_ibu"
            name="actual_ibu"
            inputMode="decimal"
            value={actualIbu}
            onChange={(e) => setActualIbu(e.target.value)}
          />
        </Field>
        <Field label="Actual EBC" id="actual_ebc">
          <Input
            id="actual_ebc"
            name="actual_ebc"
            inputMode="decimal"
            value={actualEbc}
            onChange={(e) => setActualEbc(e.target.value)}
          />
        </Field>
        <Field label="Actual volume (L)" id="actual_volume_l">
          <Input
            id="actual_volume_l"
            name="actual_volume_l"
            inputMode="decimal"
            value={actualVolumeL}
            onChange={(e) => setActualVolumeL(e.target.value)}
          />
        </Field>
      </div>

      <div className="space-y-2">
        <Label htmlFor="notes">Notes</Label>
        <Textarea
          id="notes"
          name="notes"
          rows={3}
          value={notes}
          onChange={(e) => setNotes(e.target.value)}
        />
      </div>

      {state?.error ? (
        <p
          role="alert"
          className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
        >
          {state.error}
        </p>
      ) : null}

      <div className="flex justify-end">
        <SubmitButton />
      </div>
    </form>
  );
}

function Field({
  label,
  id,
  children,
}: {
  label: string;
  id: string;
  children: React.ReactNode;
}) {
  return (
    <div className="space-y-1.5">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}
