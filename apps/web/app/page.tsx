import { cn } from "@/lib/utils";

type HealthResponse = {
  status?: string;
  [key: string]: unknown;
};

type HealthResult =
  | { ok: true; data: HealthResponse }
  | { ok: false; error: string };

async function fetchHealth(): Promise<HealthResult> {
  // Server-side fetch needs an absolute URL. In dev we hit the FastAPI server
  // directly on localhost:8000; in prod on Vercel, API_INTERNAL_URL should
  // point at the deployed API origin (or be left to default if /api/* lives
  // on the same Vercel deployment — in that case set it to the deployment URL).
  const base = process.env.API_INTERNAL_URL ?? "http://localhost:8000";
  const url = `${base.replace(/\/$/, "")}/api/healthz`;

  try {
    const res = await fetch(url, { cache: "no-store" });
    if (!res.ok) {
      return { ok: false, error: `HTTP ${res.status} ${res.statusText}` };
    }
    const data = (await res.json()) as HealthResponse;
    return { ok: true, data };
  } catch (err) {
    return {
      ok: false,
      error: err instanceof Error ? err.message : String(err),
    };
  }
}

export default async function Page() {
  const result = await fetchHealth();

  return (
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col items-center justify-center gap-8 p-6">
      <header className="text-center">
        <h1 className="text-4xl font-bold tracking-tight">
          Bryggeriet &mdash; The Brewery
        </h1>
        <p className="mt-2 text-slate-600">Manage your brews.</p>
      </header>

      <section
        className={cn(
          "w-full rounded-xl border bg-white p-6 shadow-sm",
          result.ok ? "border-emerald-200" : "border-rose-200",
        )}
      >
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold">API health</h2>
          <span
            className={cn(
              "rounded-full px-2 py-0.5 text-xs font-medium",
              result.ok
                ? "bg-emerald-100 text-emerald-800"
                : "bg-rose-100 text-rose-800",
            )}
          >
            {result.ok ? "up" : "down"}
          </span>
        </div>
        <pre className="mt-4 overflow-x-auto rounded-lg bg-slate-900 p-4 text-sm text-slate-100">
          {JSON.stringify(result.ok ? result.data : { error: result.error }, null, 2)}
        </pre>
      </section>
    </main>
  );
}
