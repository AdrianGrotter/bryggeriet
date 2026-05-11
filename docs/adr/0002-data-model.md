# 0002: Data Model

**Status:** Proposed

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

**Design Specification:** [0002: Data Model - Design Specification](../design/0002-data-model.md)

**Related ADRs:**
- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0003: Authentication & Sessions](0003-authentication-sessions.md)
- [0006: Dependency Management](0006-dependency-management.md)
- [0007: Defer Observability](0007-defer-observability.md)

---

## Context

Bryggeriet stores homebrew **recipes** (the plan: grains, hops, yeasts, additionals, mashing steps, fermentation profiles, target gravities, target carbonation), **brews** (concrete attempts to brew a recipe, with actual measurements and a lifecycle status), and a **brew event log** (gravity readings, dry-hop additions, racking, bottling, notes — anything that happens to a brew over its weeks-long life).

An earlier exploratory sketch lived in a Prisma schema. That sketch had four problems we are correcting in this ADR:

1. **Contradictory many-to-many ingredients.** The Prisma sketch declared `recipe_grains` etc. as M2M tables but also kept ingredient values (amount, EBC, alpha acid) on the join row, which only makes sense for 1:N. We commit to **one-to-many**: a `recipe_grains` row belongs to exactly one recipe.
2. **Integer-typed brewing values.** Gravities (`1.052`), ABV (`5.20`), IBU (`42.5`), and EBC are not integers. The sketch used `Int` for some of these. We move every brewing value to `NUMERIC(p, s)` with explicit precision.
3. **No ownership.** The sketch had no FK from recipes/brews to a user. Bryggeriet is friends-only and every recipe and brew has an owner.
4. **No brew event log.** A brew is a multi-week process. Denormalizing every observation as a column on `brews` does not scale to dry-hop additions, multiple gravity readings, racking dates, etc. We add a separate append-only `brew_events` table.

The data model is the foundation for the FastAPI service ([ADR 0001](0001-system-architecture-overview.md)) and is shaped by the choice of SQLAlchemy 2.0 + Alembic on PostgreSQL 16 ([ADR 0006](0006-dependency-management.md)).

---

## Decision

### Tables

We define **eleven** tables. Ten are owned by this ADR; `sessions` is referenced from [ADR 0003: Authentication & Sessions](0003-authentication-sessions.md) and its schema is defined there.

| Table | Purpose |
|---|---|
| `users` | The friend group's accounts; owns recipes and brews. |
| `sessions` | Server-side session records — schema in [ADR 0003](0003-authentication-sessions.md). |
| `recipes` | A homebrew recipe (the plan): targets, carbonation, notes. |
| `recipe_grains` | Grain bill rows for a recipe, ordered. |
| `recipe_yeasts` | Yeast strain rows for a recipe, ordered. |
| `recipe_hops` | Hop additions for a recipe, ordered; flags for dry-hop and first-wort-hop. |
| `recipe_additionals` | Non-grain/non-hop adjuncts (e.g. Irish moss, fruit, spices), ordered. |
| `recipe_mashings` | Mash steps (rest temperature + duration), ordered. |
| `recipe_fermentations` | Fermentation steps (target temperature + duration in days), ordered. |
| `brews` | A concrete brew attempt of a recipe, with status and actual measurements. |
| `brew_events` | Append-only event log per brew (gravity readings, dry-hops, racking, notes, …). |

Full column lists, types, and constraints are in the [Design Specification](../design/0002-data-model.md).

### Column-typing conventions

These conventions apply uniformly across every table.

1. **Primary keys: `BIGINT GENERATED ALWAYS AS IDENTITY`.** Autoincrementing 64-bit integers. No UUIDs.
2. **Timestamps: `TIMESTAMPTZ`.** Mutable rows have `created_at` and `updated_at` (both `NOT NULL DEFAULT now()`; `updated_at` is bumped by application code). Append-only rows (`brew_events`, `sessions`) have `created_at` only.
3. **Units in column names.** Every numeric value carries its unit: `target_volume_l`, `temperature_c`, `duration_min`, `duration_days`, `amount_g`, `alpha_acid_pct`, `priming_sugar_g`, `carb_pressure_bar`, `carb_co2_volumes`. Never bare `volume`, `temperature`, `amount`.
4. **Numeric precision.** Firm, repository-wide:

   | Concept | Type | Example |
   |---|---|---|
   | Specific gravities (`target_og`, `actual_og`, `target_fg`, `actual_fg`) | `NUMERIC(4,3)` | `1.052` |
   | ABV (`target_abv`, `actual_abv`) | `NUMERIC(4,2)` | `5.20` |
   | IBU (`target_ibu`, `actual_ibu`) | `NUMERIC(5,1)` | `42.5` |
   | EBC (`target_ebc`, `actual_ebc`, grain `ebc`) | `NUMERIC(5,1)` | `12.5` |
   | Volumes (`target_volume_l`, `actual_volume_l`) | `NUMERIC(6,2)` | `23.50` |
   | Temperatures (`temperature_c`, `carb_temperature_c`) | `NUMERIC(4,1)` | `67.5` |
   | Grain / additional masses (`amount_g`) | `NUMERIC(7,1)` | `5500.0` |
   | Hop / yeast masses (`amount_g`) | `NUMERIC(6,2)` | `28.35` |
   | Alpha-acid (`alpha_acid_pct`) | `NUMERIC(4,2)` | `12.50` |
   | CO₂ volumes (`carb_co2_volumes`) | `NUMERIC(4,2)` | `2.40` |
   | Carbonation pressure (`carb_pressure_bar`) | `NUMERIC(4,2)` | `1.20` |
   | Priming sugar (`priming_sugar_g`) | `NUMERIC(6,1)` | `120.0` |
   | Durations and integer counts (`duration_min`, `duration_days`, `boil_time_min`, `position`) | `INTEGER` | `60` |

5. **Enums as `VARCHAR` + `CHECK`.** Not native PG `ENUM`. Applies to `brews.status` (`planned | brewing | fermenting | conditioning | completed | abandoned`) and `brew_events.kind` (`note | gravity_reading | temperature_reading | dry_hop | racking | bottling | sampling | other`).

6. **Child-row ordering.** Every `recipe_*` child table has `position INTEGER NOT NULL` and a composite `UNIQUE(recipe_id, position)`. A child belongs to exactly one recipe (one-to-many).

7. **Ownership.** `recipes.owner_id` and `brews.owner_id` are `BIGINT NOT NULL` FKs to `users(id)`. Read-access policy (the "friends-only" rule) is **out of scope for the data model**: it is enforced in the FastAPI service layer, not via row-level security.

8. **Brew lifecycle timestamps.** `brews.created_at` (row insert), `brews.brewed_at` (brew day; nullable until status leaves `planned`), `brews.completed_at` (nullable until `status = 'completed'`).

9. **Brew event payload.** `brew_events.payload JSONB` carries kind-specific data — e.g. `{"sg": 1.052}` for a `gravity_reading`. No schema enforcement at the DB level; payload shape is validated in the Pydantic models.

---

## Rationale

### Why BIGINT IDs over UUIDs?

Bryggeriet is a single-tenant app for one friend group. There is no merge-from-offline-client scenario, no public ID-guessing concern (URLs sit behind authentication), and no sharding plan. `BIGINT` keys are shorter in URLs (`/brews/42` vs. `/brews/9b8a…`), trivially readable in logs, and free-of-charge to generate (`GENERATED ALWAYS AS IDENTITY`). We accept the trade-off that IDs are guessable and sequential — that is mitigated by authentication, not by ID opacity.

### Why NUMERIC for brewing values?

Specific gravities, ABV, IBU, and EBC are decimals with meaningful precision (a gravity of `1.052` vs `1.053` is a real difference; a SQL `REAL` rounds it away). `DOUBLE PRECISION` would work numerically but is the wrong intent: these are user-entered decimal measurements, not floating-point math results. `NUMERIC(p, s)` makes the precision contract explicit at the schema level and matches what brewers actually write on paper.

### Why a `brew_events` table instead of denormalized columns on `brews`?

A brew is a 4–8 week process with a variable number of observations: multiple gravity readings, possibly several dry-hop additions, a racking, a bottling, ad-hoc tasting notes. Denormalizing this onto `brews` would either cap how much history we can store (`gravity_1`, `gravity_2`, `gravity_3` — what about the fourth?) or sprawl into nullable columns. An append-only event log with a `kind` discriminator and a JSONB `payload` cleanly models the timeline, sorts naturally by `occurred_at`, and accepts new event kinds without schema changes.

### Why VARCHAR + CHECK over native PG ENUM for status?

Native PG `ENUM` requires `ALTER TYPE ... ADD VALUE` in a separate transaction and is awkward to reorder or remove from. SQLAlchemy + Alembic's autogenerate support for native enums is also historically clunky (especially when adding values). `VARCHAR(20) CHECK (status IN (...))` is portable, trivially diff-able in Alembic, and adding a new status is a one-line `ALTER TABLE ... DROP CONSTRAINT ... ADD CONSTRAINT ...` migration. We accept that the values appear as strings in the DB rather than as a typed enum — that's fine; the Python side has a `StrEnum` for compile-time safety.

### Why one-to-many child rows instead of a shared dictionary of ingredients?

The early Prisma sketch implied an M2M from recipes to a shared ingredient catalog. We deliberately don't model that. Each `recipe_grains` row stores the grain by name as a free-form string. The trade-off is duplication: "Pilsner Malt" will appear as a string in dozens of recipes, with no foreign key linking them to a canonical row. At our scale (one friend group, low hundreds of recipes for the foreseeable future) this is the right call — it removes a whole sub-problem of catalog curation, name normalization, and "who can add a new ingredient?". A normalized catalog is a clear future direction, not a v1 requirement.

### Why units in column names?

Brewing has too many overlapping units to leave ambiguous: pounds vs. grams vs. kilos, Fahrenheit vs. Celsius, US gallons vs. imperial gallons vs. litres, days vs. minutes vs. hours. A bare `volume` column invites a future bug where someone writes `5.0` meaning gallons into a column the rest of the codebase reads as litres. `target_volume_l` makes that bug a schema mismatch rather than a silent data error. Every numeric column has its unit suffixed.

---

## Consequences

### Positive

1. **Self-documenting schema**: units in column names and `NUMERIC(p, s)` precision contracts mean a reader (or a future Claude) does not need a glossary to understand a row.
2. **Sequential IDs are operator-friendly**: support and debugging are easier with `brew #42` than with a UUID.
3. **Brew event log scales with reality**: arbitrary observation counts, no schema change when adding event kinds, queryable timeline per brew via `(brew_id, occurred_at)` index.
4. **VARCHAR + CHECK enums migrate cleanly**: adding `'kegging'` to `brew_events.kind` is a single Alembic revision with no `ALTER TYPE` dance.

### Negative

1. **No referential integrity on ingredient names**: typos like `"Pilsner Malt"` vs. `"pilsner malt"` will silently fragment the dataset; cross-recipe ingredient analysis requires fuzzy matching until a catalog exists.
2. **Sequential IDs leak ordering and volume**: `brew #347` tells anyone with a URL roughly how active the app is and what the brew was created after. Acceptable for a closed friend group, not for public deployment.
3. **JSONB payload is unvalidated at the DB layer**: a buggy client could insert `{"sg": "high"}` into a `gravity_reading` event and the database would accept it. Application-side Pydantic validation is the only line of defense.
4. **No row-level security**: the "friends-only" read policy is enforced in FastAPI, not in PostgreSQL. A direct DB connection (e.g. an ops query gone wrong) sees everything. We accept this because there is no multi-tenant blast radius.
5. **Hard deletes**: removing a recipe `CASCADE`s through every child table and every brew that references it. Once gone, it's gone — no soft-delete safety net.

### Neutral

1. **Strings, not foreign keys, for ingredients**: a deliberate trade — simplicity now, normalization later if it ever proves needed.
2. **`brews.recipe_id` is `ON DELETE RESTRICT`**: you cannot delete a recipe that has any brew referencing it. You either delete the brews first or accept the recipe sticks around.
3. **JSONB payloads on `brew_events`**: flexibility comes at the cost of any DB-side guarantees about shape. The trade favors evolution speed over rigidity.
4. **Updated-at is application-managed**: SQLAlchemy `onupdate=func.now()` handles it; there is no DB-side trigger. A direct SQL `UPDATE` would not bump `updated_at`. Acceptable because all writes go through the FastAPI service.

---

## Future Directions

1. **Soft deletes.** Add `deleted_at TIMESTAMPTZ` to `recipes` and `brews` and filter in queries. Out of scope for v1; revisit when someone first asks "can I undo that?".
2. **Normalized ingredient catalog.** A `grains`, `hops`, `yeasts`, `additionals` set of tables with canonical names, default attributes (typical EBC, alpha-acid range, …), and FKs from the `recipe_*` tables. Pays off only once the dataset is large enough to make duplication painful.
3. **Recipe versioning.** When a brewer tweaks a recipe between brews, the current model overwrites the recipe. A `recipe_versions` table (or a snapshot of the recipe at brew time copied into a per-brew `brew_recipe_snapshot` blob) would preserve "what did we actually plan to brew on brew day?".
4. **Sharing & visibility ACLs.** Right now everything is implicitly visible to every authenticated user. A future ADR could add per-recipe and per-brew sharing scopes (`private` / `friends` / `public`) and the corresponding policy.
