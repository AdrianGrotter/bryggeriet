import type { BrewEventRead } from "@/lib/brews";

import { EventRow } from "./event-row";

type Props = {
  brewId: number;
  events: BrewEventRead[];
  isOwner: boolean;
};

export function EventList({ brewId, events, isOwner }: Props) {
  if (events.length === 0) {
    return (
      <p className="text-sm text-slate-500">
        {isOwner
          ? "No events yet — add the first one below."
          : "No events yet."}
      </p>
    );
  }
  return (
    <ol className="space-y-2">
      {events.map((e) => (
        <EventRow key={e.id} brewId={brewId} event={e} isOwner={isOwner} />
      ))}
    </ol>
  );
}
