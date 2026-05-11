import type { BrewEventRead } from "@/lib/brews";

import { EventRow } from "./event-row";

type Props = {
  brewId: number;
  events: BrewEventRead[];
};

export function EventList({ brewId, events }: Props) {
  if (events.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        No events yet &mdash; add the first one below.
      </p>
    );
  }
  return (
    <ol className="space-y-2">
      {events.map((e) => (
        <EventRow key={e.id} brewId={brewId} event={e} />
      ))}
    </ol>
  );
}
