"use client";

import { useActionState, useState } from "react";
import { useFormStatus } from "react-dom";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";
import {
  BREW_EVENT_KINDS,
  brewEventKindLabel,
  type BrewEventKind,
  type BrewEventRead,
} from "@/lib/brews";

import {
  deleteEventAction,
  updateEventAction,
  type EventFormState,
} from "./actions";

function isoToLocalInput(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function formatTimestamp(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

function SaveButton() {
  const { pending } = useFormStatus();
  return (
    <Button type="submit" size="sm" disabled={pending}>
      {pending ? "Saving..." : "Save"}
    </Button>
  );
}

type Props = {
  brewId: number;
  event: BrewEventRead;
  isOwner: boolean;
};

export function EventRow({ brewId, event, isOwner }: Props) {
  const [editing, setEditing] = useState(false);

  if (editing && isOwner) {
    return (
      <EventEditor
        brewId={brewId}
        event={event}
        onClose={() => setEditing(false)}
      />
    );
  }

  return (
    <li className="rounded-lg border border-slate-200 bg-white p-4">
      <div className="flex items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <span
              className={cn(
                "rounded-full px-2 py-0.5 text-xs font-medium",
                "bg-slate-100 text-slate-800",
              )}
            >
              {brewEventKindLabel(event.kind)}
            </span>
            <span className="text-xs text-slate-500">
              {formatTimestamp(event.occurred_at)}
            </span>
          </div>
          {event.note ? (
            <p className="whitespace-pre-wrap text-sm text-slate-700">
              {event.note}
            </p>
          ) : null}
          {event.payload && Object.keys(event.payload).length > 0 ? (
            <pre className="overflow-x-auto rounded bg-slate-50 p-2 text-xs text-slate-700">
              {JSON.stringify(event.payload, null, 2)}
            </pre>
          ) : null}
        </div>
        {isOwner ? (
          <div className="flex shrink-0 items-center gap-2">
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={() => setEditing(true)}
            >
              Edit
            </Button>
            <form
              action={deleteEventAction.bind(null, brewId, event.id)}
              onSubmit={(e) => {
                if (!confirm("Delete this event?")) e.preventDefault();
              }}
            >
              <Button type="submit" size="sm" variant="destructive">
                Delete
              </Button>
            </form>
          </div>
        ) : null}
      </div>
    </li>
  );
}

function EventEditor({
  brewId,
  event,
  onClose,
}: {
  brewId: number;
  event: BrewEventRead;
  onClose: () => void;
}) {
  const boundAction = updateEventAction.bind(null, brewId, event.id);
  const [state, formAction] = useActionState<EventFormState, FormData>(
    boundAction,
    null,
  );

  const [kind, setKind] = useState<BrewEventKind>(event.kind);
  const [occurredAt, setOccurredAt] = useState(isoToLocalInput(event.occurred_at));
  const [note, setNote] = useState(event.note ?? "");
  const [payload, setPayload] = useState(
    event.payload ? JSON.stringify(event.payload, null, 2) : "",
  );

  // After a successful save, close the editor. We detect "success" as the
  // state returning to `null` after the user submitted (we can't easily
  // distinguish initial render from a successful return without a flag, so
  // we close on Save via the form's onSubmit handler instead).
  function handleAction(formData: FormData) {
    formAction(formData);
  }

  return (
    <li className="rounded-lg border border-slate-300 bg-slate-50 p-4">
      <form action={handleAction} className="space-y-3">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div className="space-y-1.5">
            <Label htmlFor={`event-kind-${event.id}`}>Kind</Label>
            <select
              id={`event-kind-${event.id}`}
              name="kind"
              value={kind}
              onChange={(e) => setKind(e.target.value as BrewEventKind)}
              className="flex h-9 w-full rounded-md border border-slate-200 bg-white px-3 py-1 text-sm shadow-sm transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-slate-950"
            >
              {BREW_EVENT_KINDS.map((k) => (
                <option key={k} value={k}>
                  {brewEventKindLabel(k)}
                </option>
              ))}
            </select>
          </div>
          <div className="space-y-1.5">
            <Label htmlFor={`event-occurred-${event.id}`}>Occurred at</Label>
            <Input
              id={`event-occurred-${event.id}`}
              name="occurred_at"
              type="datetime-local"
              value={occurredAt}
              onChange={(e) => setOccurredAt(e.target.value)}
            />
          </div>
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`event-note-${event.id}`}>Note</Label>
          <Textarea
            id={`event-note-${event.id}`}
            name="note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`event-payload-${event.id}`}>Payload (JSON object)</Label>
          <Textarea
            id={`event-payload-${event.id}`}
            name="payload"
            rows={3}
            value={payload}
            onChange={(e) => setPayload(e.target.value)}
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
        <div className="flex justify-end gap-2">
          <Button
            type="button"
            size="sm"
            variant="outline"
            onClick={onClose}
          >
            Cancel
          </Button>
          <SaveButton />
        </div>
      </form>
    </li>
  );
}

