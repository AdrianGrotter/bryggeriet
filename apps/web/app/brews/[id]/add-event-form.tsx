"use client";

import { useActionState, useState } from "react";
import { useFormStatus } from "react-dom";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import {
  BREW_EVENT_KINDS,
  brewEventKindLabel,
  type BrewEventKind,
} from "@/lib/brews";

import { addEventAction, type EventFormState } from "./actions";

function nowLocalIso(): string {
  // datetime-local wants `YYYY-MM-DDTHH:MM` in local time.
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function SubmitButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" disabled={pending}>
      {pending ? "Adding..." : "Add event"}
    </Button>
  );
}

type Props = {
  brewId: number;
};

export function AddEventForm({ brewId }: Props) {
  const boundAction = addEventAction.bind(null, brewId);
  const [state, formAction] = useActionState<EventFormState, FormData>(
    boundAction,
    null,
  );

  const [kind, setKind] = useState<BrewEventKind>("note");
  const [occurredAt, setOccurredAt] = useState<string>(nowLocalIso());
  const [note, setNote] = useState<string>("");
  const [payload, setPayload] = useState<string>("");

  // Reset the form when the action returns without error. useActionState
  // re-renders with state === null on a success path from our action.
  function handleAction(formData: FormData) {
    formAction(formData);
    // The action will revalidate; clear input on the client immediately so the
    // user can keep typing without re-clearing manually.
    setNote("");
    setPayload("");
    setOccurredAt(nowLocalIso());
  }

  return (
    <form
      action={handleAction}
      className="space-y-3 rounded-lg border border-dashed border-slate-200 p-4"
    >
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div className="space-y-1.5">
          <Label htmlFor="event-kind">Kind</Label>
          <select
            id="event-kind"
            name="kind"
            value={kind}
            onChange={(e) => setKind(e.target.value as BrewEventKind)}
            className="flex h-9 w-full rounded-md border border-slate-200 bg-transparent px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-slate-950"
          >
            {BREW_EVENT_KINDS.map((k) => (
              <option key={k} value={k}>
                {brewEventKindLabel(k)}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor="event-occurred_at">Occurred at</Label>
          <Input
            id="event-occurred_at"
            name="occurred_at"
            type="datetime-local"
            value={occurredAt}
            onChange={(e) => setOccurredAt(e.target.value)}
          />
        </div>
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="event-note">Note</Label>
        <Textarea
          id="event-note"
          name="note"
          rows={2}
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="What happened?"
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor="event-payload">Payload (JSON object, optional)</Label>
        <Textarea
          id="event-payload"
          name="payload"
          rows={2}
          value={payload}
          onChange={(e) => setPayload(e.target.value)}
          placeholder={`{"sg": "1.020", "temp_c": "20"}`}
          className="font-mono text-xs"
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
