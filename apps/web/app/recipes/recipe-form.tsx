"use client";

import Link from "next/link";
import { useActionState, useMemo, useState } from "react";
import { useFormStatus } from "react-dom";

import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import type {
  RecipeAdditional,
  RecipeFermentation,
  RecipeGrain,
  RecipeHop,
  RecipeMashing,
  RecipeRead,
  RecipeWrite,
  RecipeYeast,
} from "@/lib/recipes";

export type RecipeFormState = { error: string } | null;
export type RecipeFormAction = (
  prevState: RecipeFormState,
  formData: FormData,
) => Promise<RecipeFormState>;

type Props = {
  mode: "create" | "edit";
  action: RecipeFormAction;
  recipeId?: number;
  initial?: RecipeRead;
};

// Each row carries a stable `_key` for React's reconciler. The key is stripped
// before submission so it never leaks into the payload sent to the API.
type Keyed<T> = T & { _key: number };

let _rowCounter = 0;
function nextKey(): number {
  _rowCounter += 1;
  return _rowCounter;
}

function withKeys<T>(rows: T[]): Keyed<T>[] {
  return rows.map((r) => ({ ...r, _key: nextKey() }));
}

function stripKey<T>(row: Keyed<T>): T {
  const { _key, ...rest } = row as Keyed<T> & Record<string, unknown>;
  void _key;
  return rest as T;
}

/** Empty string → null. Otherwise the trimmed string. */
function nullableStr(v: string | null | undefined): string | null {
  if (v === null || v === undefined) return null;
  const t = v.trim();
  return t === "" ? null : t;
}

/** Empty / non-finite → null. Otherwise the integer. */
function nullableInt(v: string | number | null | undefined): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = typeof v === "number" ? v : Number(v);
  return Number.isFinite(n) ? Math.trunc(n) : null;
}

function SubmitButton({ mode }: { mode: "create" | "edit" }) {
  const { pending } = useFormStatus();
  const label = mode === "create" ? "Create recipe" : "Save changes";
  const pendingLabel = mode === "create" ? "Creating..." : "Saving...";
  return (
    <Button type="submit" disabled={pending}>
      {pending ? pendingLabel : label}
    </Button>
  );
}

export function RecipeForm({ mode, action, recipeId, initial }: Props) {
  const [state, formAction] = useActionState<RecipeFormState, FormData>(
    action,
    null,
  );

  // Top-level scalars.
  const [name, setName] = useState(initial?.name ?? "");
  const [notes, setNotes] = useState(initial?.notes ?? "");

  // Targets card.
  const [targetOg, setTargetOg] = useState(initial?.target_og ?? "");
  const [targetFg, setTargetFg] = useState(initial?.target_fg ?? "");
  const [targetAbv, setTargetAbv] = useState(initial?.target_abv ?? "");
  const [targetIbu, setTargetIbu] = useState(initial?.target_ibu ?? "");
  const [targetEbc, setTargetEbc] = useState(initial?.target_ebc ?? "");
  const [targetVolumeL, setTargetVolumeL] = useState(
    initial?.target_volume_l ?? "",
  );
  const [boilTimeMin, setBoilTimeMin] = useState(
    initial?.boil_time_min != null ? String(initial.boil_time_min) : "",
  );

  // Carbonation card.
  const [carbCo2Volumes, setCarbCo2Volumes] = useState(
    initial?.carb_co2_volumes ?? "",
  );
  const [carbTimeDays, setCarbTimeDays] = useState(
    initial?.carb_time_days != null ? String(initial.carb_time_days) : "",
  );
  const [carbPressureBar, setCarbPressureBar] = useState(
    initial?.carb_pressure_bar ?? "",
  );
  const [carbTemperatureC, setCarbTemperatureC] = useState(
    initial?.carb_temperature_c ?? "",
  );
  const [primingSugarType, setPrimingSugarType] = useState(
    initial?.priming_sugar_type ?? "",
  );
  const [primingSugarG, setPrimingSugarG] = useState(
    initial?.priming_sugar_g ?? "",
  );

  // Child arrays. Each row has a stable `_key` for React's reconciler.
  const [grains, setGrains] = useState<Keyed<RecipeGrain>[]>(() =>
    withKeys(initial?.grains ?? []),
  );
  const [yeasts, setYeasts] = useState<Keyed<RecipeYeast>[]>(() =>
    withKeys(initial?.yeasts ?? []),
  );
  const [hops, setHops] = useState<Keyed<RecipeHop>[]>(() =>
    withKeys(initial?.hops ?? []),
  );
  const [additionals, setAdditionals] = useState<Keyed<RecipeAdditional>[]>(() =>
    withKeys(initial?.additionals ?? []),
  );
  const [mashings, setMashings] = useState<Keyed<RecipeMashing>[]>(() =>
    withKeys(initial?.mashings ?? []),
  );
  const [fermentations, setFermentations] = useState<
    Keyed<RecipeFermentation>[]
  >(() => withKeys(initial?.fermentations ?? []));

  // Helper to update one row in any array.
  function updateRow<T>(
    setter: React.Dispatch<React.SetStateAction<Keyed<T>[]>>,
    index: number,
    patch: Partial<T>,
  ) {
    setter((rows) =>
      rows.map((r, i) => (i === index ? { ...r, ...patch } : r)),
    );
  }

  function removeRow<T>(
    setter: React.Dispatch<React.SetStateAction<Keyed<T>[]>>,
    index: number,
  ) {
    setter((rows) => rows.filter((_, i) => i !== index));
  }

  // Build the JSON payload from current state. Recomputed on every render and
  // dropped into a hidden <input name="payload"> — the server action JSON.parses
  // that one field. This keeps the form simple and avoids brittle FormData
  // parsing for nested arrays.
  const payload: RecipeWrite = useMemo(
    () => ({
      name: name.trim(),
      target_og: nullableStr(targetOg),
      target_fg: nullableStr(targetFg),
      target_abv: nullableStr(targetAbv),
      target_ibu: nullableStr(targetIbu),
      target_ebc: nullableStr(targetEbc),
      target_volume_l: nullableStr(targetVolumeL),
      boil_time_min: nullableInt(boilTimeMin),
      carb_co2_volumes: nullableStr(carbCo2Volumes),
      carb_time_days: nullableInt(carbTimeDays),
      carb_pressure_bar: nullableStr(carbPressureBar),
      carb_temperature_c: nullableStr(carbTemperatureC),
      priming_sugar_type: nullableStr(primingSugarType),
      priming_sugar_g: nullableStr(primingSugarG),
      notes: nullableStr(notes),
      grains: grains.map(stripKey).map((g) => ({
        name: g.name.trim(),
        amount_g: (g.amount_g ?? "").trim(),
        ebc: nullableStr(g.ebc),
      })),
      yeasts: yeasts.map(stripKey).map((y) => ({
        name: y.name.trim(),
        amount_g: (y.amount_g ?? "").trim(),
      })),
      hops: hops.map(stripKey).map((h) => ({
        name: h.name.trim(),
        amount_g: (h.amount_g ?? "").trim(),
        alpha_acid_pct: nullableStr(h.alpha_acid_pct),
        duration_min: nullableInt(h.duration_min) ?? 0,
        is_dry_hop: Boolean(h.is_dry_hop),
        is_fwh: Boolean(h.is_fwh),
      })),
      additionals: additionals.map(stripKey).map((a) => ({
        name: a.name.trim(),
        amount_g: (a.amount_g ?? "").trim(),
        duration_min: nullableInt(a.duration_min ?? null),
      })),
      mashings: mashings.map(stripKey).map((m) => ({
        duration_min: nullableInt(m.duration_min) ?? 0,
        temperature_c: (m.temperature_c ?? "").trim(),
      })),
      fermentations: fermentations.map(stripKey).map((f) => ({
        duration_days: nullableInt(f.duration_days) ?? 0,
        temperature_c: (f.temperature_c ?? "").trim(),
      })),
    }),
    [
      name,
      notes,
      targetOg,
      targetFg,
      targetAbv,
      targetIbu,
      targetEbc,
      targetVolumeL,
      boilTimeMin,
      carbCo2Volumes,
      carbTimeDays,
      carbPressureBar,
      carbTemperatureC,
      primingSugarType,
      primingSugarG,
      grains,
      yeasts,
      hops,
      additionals,
      mashings,
      fermentations,
    ],
  );

  const cancelHref =
    mode === "edit" && recipeId != null ? `/recipes/${recipeId}` : "/recipes";

  return (
    <form action={formAction} className="space-y-6">
      <input
        type="hidden"
        name="payload"
        value={JSON.stringify(payload)}
        readOnly
      />

      <Card>
        <CardHeader>
          <CardTitle>Basics</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="space-y-2">
            <Label htmlFor="name">Name</Label>
            <Input
              id="name"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              maxLength={200}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="notes">Notes</Label>
            <Textarea
              id="notes"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              rows={4}
            />
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Targets</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="Target OG" id="target_og">
            <Input
              id="target_og"
              inputMode="decimal"
              placeholder="1.052"
              value={targetOg ?? ""}
              onChange={(e) => setTargetOg(e.target.value)}
            />
          </Field>
          <Field label="Target FG" id="target_fg">
            <Input
              id="target_fg"
              inputMode="decimal"
              placeholder="1.010"
              value={targetFg ?? ""}
              onChange={(e) => setTargetFg(e.target.value)}
            />
          </Field>
          <Field label="Target ABV (%)" id="target_abv">
            <Input
              id="target_abv"
              inputMode="decimal"
              placeholder="5.5"
              value={targetAbv ?? ""}
              onChange={(e) => setTargetAbv(e.target.value)}
            />
          </Field>
          <Field label="Target IBU" id="target_ibu">
            <Input
              id="target_ibu"
              inputMode="decimal"
              placeholder="35"
              value={targetIbu ?? ""}
              onChange={(e) => setTargetIbu(e.target.value)}
            />
          </Field>
          <Field label="Target EBC" id="target_ebc">
            <Input
              id="target_ebc"
              inputMode="decimal"
              placeholder="12"
              value={targetEbc ?? ""}
              onChange={(e) => setTargetEbc(e.target.value)}
            />
          </Field>
          <Field label="Target volume (L)" id="target_volume_l">
            <Input
              id="target_volume_l"
              inputMode="decimal"
              placeholder="20"
              value={targetVolumeL ?? ""}
              onChange={(e) => setTargetVolumeL(e.target.value)}
            />
          </Field>
          <Field label="Boil time (min)" id="boil_time_min">
            <Input
              id="boil_time_min"
              inputMode="numeric"
              placeholder="60"
              value={boilTimeMin}
              onChange={(e) => setBoilTimeMin(e.target.value)}
            />
          </Field>
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Carbonation</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <Field label="CO2 volumes" id="carb_co2_volumes">
            <Input
              id="carb_co2_volumes"
              inputMode="decimal"
              value={carbCo2Volumes ?? ""}
              onChange={(e) => setCarbCo2Volumes(e.target.value)}
            />
          </Field>
          <Field label="Carb time (days)" id="carb_time_days">
            <Input
              id="carb_time_days"
              inputMode="numeric"
              value={carbTimeDays}
              onChange={(e) => setCarbTimeDays(e.target.value)}
            />
          </Field>
          <Field label="Pressure (bar)" id="carb_pressure_bar">
            <Input
              id="carb_pressure_bar"
              inputMode="decimal"
              value={carbPressureBar ?? ""}
              onChange={(e) => setCarbPressureBar(e.target.value)}
            />
          </Field>
          <Field label="Temperature (°C)" id="carb_temperature_c">
            <Input
              id="carb_temperature_c"
              inputMode="decimal"
              value={carbTemperatureC ?? ""}
              onChange={(e) => setCarbTemperatureC(e.target.value)}
            />
          </Field>
          <Field label="Priming sugar type" id="priming_sugar_type">
            <Input
              id="priming_sugar_type"
              value={primingSugarType ?? ""}
              onChange={(e) => setPrimingSugarType(e.target.value)}
              maxLength={50}
            />
          </Field>
          <Field label="Priming sugar (g)" id="priming_sugar_g">
            <Input
              id="priming_sugar_g"
              inputMode="decimal"
              value={primingSugarG ?? ""}
              onChange={(e) => setPrimingSugarG(e.target.value)}
            />
          </Field>
        </CardContent>
      </Card>

      <RowsCard
        title="Grains"
        rows={grains}
        onAdd={() =>
          setGrains((rows) => [
            ...rows,
            { _key: nextKey(), name: "", amount_g: "", ebc: "" },
          ])
        }
        onRemove={(i) => removeRow(setGrains, i)}
        columns={[
          { header: "Name", width: "minmax(0, 2fr)" },
          { header: "Amount (g)", width: "minmax(0, 1fr)" },
          { header: "EBC", width: "minmax(0, 1fr)" },
        ]}
        renderRow={(row, i) => (
          <>
            <Input
              aria-label="Grain name"
              value={row.name}
              onChange={(e) =>
                updateRow(setGrains, i, { name: e.target.value })
              }
              required
            />
            <Input
              aria-label="Amount (g)"
              inputMode="decimal"
              value={row.amount_g}
              onChange={(e) =>
                updateRow(setGrains, i, { amount_g: e.target.value })
              }
              required
            />
            <Input
              aria-label="EBC"
              inputMode="decimal"
              value={row.ebc ?? ""}
              onChange={(e) => updateRow(setGrains, i, { ebc: e.target.value })}
            />
          </>
        )}
      />

      <RowsCard
        title="Yeasts"
        rows={yeasts}
        onAdd={() =>
          setYeasts((rows) => [
            ...rows,
            { _key: nextKey(), name: "", amount_g: "" },
          ])
        }
        onRemove={(i) => removeRow(setYeasts, i)}
        columns={[
          { header: "Name", width: "minmax(0, 2fr)" },
          { header: "Amount (g)", width: "minmax(0, 1fr)" },
        ]}
        renderRow={(row, i) => (
          <>
            <Input
              aria-label="Yeast name"
              value={row.name}
              onChange={(e) =>
                updateRow(setYeasts, i, { name: e.target.value })
              }
              required
            />
            <Input
              aria-label="Amount (g)"
              inputMode="decimal"
              value={row.amount_g}
              onChange={(e) =>
                updateRow(setYeasts, i, { amount_g: e.target.value })
              }
              required
            />
          </>
        )}
      />

      <RowsCard
        title="Hops"
        rows={hops}
        onAdd={() =>
          setHops((rows) => [
            ...rows,
            {
              _key: nextKey(),
              name: "",
              amount_g: "",
              alpha_acid_pct: "",
              duration_min: 0,
              is_dry_hop: false,
              is_fwh: false,
            },
          ])
        }
        onRemove={(i) => removeRow(setHops, i)}
        columns={[
          { header: "Name", width: "minmax(0, 2fr)" },
          { header: "Amount (g)", width: "minmax(0, 1fr)" },
          { header: "Alpha (%)", width: "minmax(0, 1fr)" },
          { header: "Duration (min)", width: "minmax(0, 1fr)" },
          { header: "Dry hop", width: "minmax(0, 0.5fr)" },
          { header: "FWH", width: "minmax(0, 0.5fr)" },
        ]}
        renderRow={(row, i) => (
          <>
            <Input
              aria-label="Hop name"
              value={row.name}
              onChange={(e) => updateRow(setHops, i, { name: e.target.value })}
              required
            />
            <Input
              aria-label="Amount (g)"
              inputMode="decimal"
              value={row.amount_g}
              onChange={(e) =>
                updateRow(setHops, i, { amount_g: e.target.value })
              }
              required
            />
            <Input
              aria-label="Alpha acid (%)"
              inputMode="decimal"
              value={row.alpha_acid_pct ?? ""}
              onChange={(e) =>
                updateRow(setHops, i, { alpha_acid_pct: e.target.value })
              }
            />
            <Input
              aria-label="Duration (min)"
              inputMode="numeric"
              value={String(row.duration_min ?? "")}
              onChange={(e) =>
                updateRow(setHops, i, {
                  duration_min: nullableInt(e.target.value) ?? 0,
                })
              }
              required
            />
            <div className="flex items-center justify-center">
              <input
                type="checkbox"
                aria-label="Dry hop"
                className="h-4 w-4"
                checked={row.is_dry_hop}
                onChange={(e) =>
                  updateRow(setHops, i, { is_dry_hop: e.target.checked })
                }
              />
            </div>
            <div className="flex items-center justify-center">
              <input
                type="checkbox"
                aria-label="First wort hop"
                className="h-4 w-4"
                checked={row.is_fwh}
                onChange={(e) =>
                  updateRow(setHops, i, { is_fwh: e.target.checked })
                }
              />
            </div>
          </>
        )}
      />

      <RowsCard
        title="Additionals"
        rows={additionals}
        onAdd={() =>
          setAdditionals((rows) => [
            ...rows,
            {
              _key: nextKey(),
              name: "",
              amount_g: "",
              duration_min: null,
            },
          ])
        }
        onRemove={(i) => removeRow(setAdditionals, i)}
        columns={[
          { header: "Name", width: "minmax(0, 2fr)" },
          { header: "Amount (g)", width: "minmax(0, 1fr)" },
          { header: "Duration (min)", width: "minmax(0, 1fr)" },
        ]}
        renderRow={(row, i) => (
          <>
            <Input
              aria-label="Additional name"
              value={row.name}
              onChange={(e) =>
                updateRow(setAdditionals, i, { name: e.target.value })
              }
              required
            />
            <Input
              aria-label="Amount (g)"
              inputMode="decimal"
              value={row.amount_g}
              onChange={(e) =>
                updateRow(setAdditionals, i, { amount_g: e.target.value })
              }
              required
            />
            <Input
              aria-label="Duration (min)"
              inputMode="numeric"
              value={row.duration_min != null ? String(row.duration_min) : ""}
              onChange={(e) =>
                updateRow(setAdditionals, i, {
                  duration_min: nullableInt(e.target.value),
                })
              }
            />
          </>
        )}
      />

      <RowsCard
        title="Mashings"
        rows={mashings}
        onAdd={() =>
          setMashings((rows) => [
            ...rows,
            {
              _key: nextKey(),
              duration_min: 0,
              temperature_c: "",
            },
          ])
        }
        onRemove={(i) => removeRow(setMashings, i)}
        columns={[
          { header: "Duration (min)", width: "minmax(0, 1fr)" },
          { header: "Temperature (°C)", width: "minmax(0, 1fr)" },
        ]}
        renderRow={(row, i) => (
          <>
            <Input
              aria-label="Duration (min)"
              inputMode="numeric"
              value={String(row.duration_min ?? "")}
              onChange={(e) =>
                updateRow(setMashings, i, {
                  duration_min: nullableInt(e.target.value) ?? 0,
                })
              }
              required
            />
            <Input
              aria-label="Temperature (°C)"
              inputMode="decimal"
              value={row.temperature_c}
              onChange={(e) =>
                updateRow(setMashings, i, { temperature_c: e.target.value })
              }
              required
            />
          </>
        )}
      />

      <RowsCard
        title="Fermentations"
        rows={fermentations}
        onAdd={() =>
          setFermentations((rows) => [
            ...rows,
            {
              _key: nextKey(),
              duration_days: 0,
              temperature_c: "",
            },
          ])
        }
        onRemove={(i) => removeRow(setFermentations, i)}
        columns={[
          { header: "Duration (days)", width: "minmax(0, 1fr)" },
          { header: "Temperature (°C)", width: "minmax(0, 1fr)" },
        ]}
        renderRow={(row, i) => (
          <>
            <Input
              aria-label="Duration (days)"
              inputMode="numeric"
              value={String(row.duration_days ?? "")}
              onChange={(e) =>
                updateRow(setFermentations, i, {
                  duration_days: nullableInt(e.target.value) ?? 0,
                })
              }
              required
            />
            <Input
              aria-label="Temperature (°C)"
              inputMode="decimal"
              value={row.temperature_c}
              onChange={(e) =>
                updateRow(setFermentations, i, {
                  temperature_c: e.target.value,
                })
              }
              required
            />
          </>
        )}
      />

      {state?.error ? (
        <p
          role="alert"
          className="rounded-md border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800"
        >
          {state.error}
        </p>
      ) : null}

      <div className="flex items-center justify-end gap-2">
        <Button type="button" variant="outline" asChild>
          <Link href={cancelHref}>Cancel</Link>
        </Button>
        <SubmitButton mode={mode} />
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
    <div className="space-y-2">
      <Label htmlFor={id}>{label}</Label>
      {children}
    </div>
  );
}

type Column = { header: string; width: string };

function RowsCard<T>({
  title,
  rows,
  columns,
  renderRow,
  onAdd,
  onRemove,
}: {
  title: string;
  rows: Keyed<T>[];
  columns: Column[];
  renderRow: (row: Keyed<T>, index: number) => React.ReactNode;
  onAdd: () => void;
  onRemove: (index: number) => void;
}) {
  // CSS grid template = each column's width + a fixed trailing column for the
  // delete button. We use a single grid for header + rows so columns align.
  const gridTemplate = `${columns.map((c) => c.width).join(" ")} 40px`;
  return (
    <Card>
      <CardHeader className="flex flex-row items-center justify-between space-y-0">
        <CardTitle>{title}</CardTitle>
        <Button type="button" size="sm" variant="outline" onClick={onAdd}>
          Add {title.toLowerCase().replace(/s$/, "")}
        </Button>
      </CardHeader>
      <CardContent className="space-y-2">
        {rows.length === 0 ? (
          <p className="text-sm text-slate-500">
            No {title.toLowerCase()} yet.
          </p>
        ) : (
          <>
            <div
              className="hidden gap-2 text-xs font-medium text-slate-500 sm:grid"
              style={{ gridTemplateColumns: gridTemplate }}
            >
              {columns.map((c) => (
                <div key={c.header}>{c.header}</div>
              ))}
              <div />
            </div>
            <div className="space-y-2">
              {rows.map((row, i) => (
                <div
                  key={row._key}
                  className="grid grid-cols-1 gap-2 sm:gap-2"
                  style={{
                    gridTemplateColumns: gridTemplate,
                  }}
                >
                  {renderRow(row, i)}
                  <Button
                    type="button"
                    variant="ghost"
                    size="icon"
                    aria-label={`Remove ${title.toLowerCase()} row`}
                    onClick={() => onRemove(i)}
                  >
                    &times;
                  </Button>
                </div>
              ))}
            </div>
          </>
        )}
      </CardContent>
    </Card>
  );
}
