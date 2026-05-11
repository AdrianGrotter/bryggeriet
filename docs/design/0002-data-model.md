# 0002: Data Model - Design Specification

**Related ADR:** [0002: Data Model](../adr/0002-data-model.md)

**Date:** 2026-05-11

**Context:** Friends-only homebrew tracking app

---

## Overview

This spec is the schema-level companion to [ADR 0002: Data Model](../adr/0002-data-model.md). It enumerates every table owned by the data-model ADR (ten of them — `sessions` is owned by ADR 0003), gives the full column list with types and constraints, draws the entity relationships, and lists the explicit indexes the application relies on. Schemas reflect PostgreSQL 16 syntax; SQLAlchemy 2.0 models in the API project (`apps/api`) are generated against this spec and the Alembic migration history is the source of truth.

### Related Documents

- [0001: System Architecture Overview](0001-system-architecture-overview.md)
- [0003: Authentication & Sessions](0003-authentication-sessions.md) — defines the `sessions` table
- [0006: Dependency Management](0006-dependency-management.md) — pins SQLAlchemy / Alembic versions

---

## Entity Relationships

```mermaid
erDiagram
    users ||--o{ recipes : "owns"
    users ||--o{ brews : "owns"
    users ||--o{ sessions : "has (ADR 0003)"
    recipes ||--o{ brews : "is brewed as"
    recipes ||--o{ recipe_grains : "has"
    recipes ||--o{ recipe_yeasts : "has"
    recipes ||--o{ recipe_hops : "has"
    recipes ||--o{ recipe_additionals : "has"
    recipes ||--o{ recipe_mashings : "has"
    recipes ||--o{ recipe_fermentations : "has"
    brews ||--o{ brew_events : "logs"

    users {
        bigint id PK
        varchar name
        varchar email UK
        varchar password_hash
        timestamptz created_at
        timestamptz updated_at
    }
    recipes {
        bigint id PK
        bigint owner_id FK
        varchar name
        numeric target_og
        numeric target_fg
        numeric target_abv
        numeric target_ibu
        numeric target_ebc
        integer boil_time_min
        numeric target_volume_l
        numeric carb_co2_volumes
        integer carb_time_days
        numeric carb_pressure_bar
        numeric carb_temperature_c
        varchar priming_sugar_type
        numeric priming_sugar_g
        text notes
        timestamptz created_at
        timestamptz updated_at
    }
    brews {
        bigint id PK
        bigint owner_id FK
        bigint recipe_id FK
        varchar name
        varchar status
        numeric actual_og
        numeric actual_fg
        numeric actual_abv
        numeric actual_ibu
        numeric actual_ebc
        numeric actual_volume_l
        text notes
        timestamptz brewed_at
        timestamptz completed_at
        timestamptz created_at
        timestamptz updated_at
    }
    brew_events {
        bigint id PK
        bigint brew_id FK
        varchar kind
        timestamptz occurred_at
        text note
        jsonb payload
        timestamptz created_at
    }
    recipe_grains {
        bigint id PK
        bigint recipe_id FK
        varchar name
        numeric amount_g
        numeric ebc
        integer position
        timestamptz created_at
        timestamptz updated_at
    }
    recipe_yeasts {
        bigint id PK
        bigint recipe_id FK
        varchar name
        numeric amount_g
        integer position
        timestamptz created_at
        timestamptz updated_at
    }
    recipe_hops {
        bigint id PK
        bigint recipe_id FK
        varchar name
        numeric amount_g
        numeric alpha_acid_pct
        integer duration_min
        boolean is_dry_hop
        boolean is_fwh
        integer position
        timestamptz created_at
        timestamptz updated_at
    }
    recipe_additionals {
        bigint id PK
        bigint recipe_id FK
        varchar name
        numeric amount_g
        integer duration_min
        integer position
        timestamptz created_at
        timestamptz updated_at
    }
    recipe_mashings {
        bigint id PK
        bigint recipe_id FK
        integer duration_min
        numeric temperature_c
        integer position
        timestamptz created_at
        timestamptz updated_at
    }
    recipe_fermentations {
        bigint id PK
        bigint recipe_id FK
        integer duration_days
        numeric temperature_c
        integer position
        timestamptz created_at
        timestamptz updated_at
    }
```

Cardinality summary:

- `users` 1 — N `recipes` (owner)
- `users` 1 — N `brews` (owner)
- `recipes` 1 — N `brews` (a recipe can be brewed many times)
- `recipes` 1 — N each of `recipe_grains`, `recipe_yeasts`, `recipe_hops`, `recipe_additionals`, `recipe_mashings`, `recipe_fermentations`
- `brews` 1 — N `brew_events`
- `users` 1 — N `sessions` (see [ADR 0003](../adr/0003-authentication-sessions.md))

---

## Table Schemas

### `users`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `name` | `VARCHAR(120)` | `NOT NULL` |
| `email` | `VARCHAR(254)` | `NOT NULL`, `UNIQUE` |
| `password_hash` | `VARCHAR(255)` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

### `sessions`

Schema owned by [ADR 0003: Authentication & Sessions](../adr/0003-authentication-sessions.md). Not duplicated here.

### `recipes`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `owner_id` | `BIGINT` | `NOT NULL`, FK → `users(id)` `ON DELETE CASCADE` |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `target_og` | `NUMERIC(4,3)` | nullable |
| `target_fg` | `NUMERIC(4,3)` | nullable |
| `target_abv` | `NUMERIC(4,2)` | nullable |
| `target_ibu` | `NUMERIC(5,1)` | nullable |
| `target_ebc` | `NUMERIC(5,1)` | nullable |
| `boil_time_min` | `INTEGER` | nullable |
| `target_volume_l` | `NUMERIC(6,2)` | nullable |
| `carb_co2_volumes` | `NUMERIC(4,2)` | nullable |
| `carb_time_days` | `INTEGER` | nullable |
| `carb_pressure_bar` | `NUMERIC(4,2)` | nullable |
| `carb_temperature_c` | `NUMERIC(4,1)` | nullable |
| `priming_sugar_type` | `VARCHAR(50)` | nullable |
| `priming_sugar_g` | `NUMERIC(6,1)` | nullable |
| `notes` | `TEXT` | nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

### `recipe_grains`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE CASCADE` |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `amount_g` | `NUMERIC(7,1)` | `NOT NULL` |
| `ebc` | `NUMERIC(5,1)` | nullable |
| `position` | `INTEGER` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `UNIQUE(recipe_id, position)`

### `recipe_yeasts`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE CASCADE` |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `amount_g` | `NUMERIC(6,2)` | `NOT NULL` |
| `position` | `INTEGER` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `UNIQUE(recipe_id, position)`

### `recipe_hops`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE CASCADE` |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `amount_g` | `NUMERIC(6,2)` | `NOT NULL` |
| `alpha_acid_pct` | `NUMERIC(4,2)` | nullable |
| `duration_min` | `INTEGER` | `NOT NULL` |
| `is_dry_hop` | `BOOLEAN` | `NOT NULL DEFAULT false` |
| `is_fwh` | `BOOLEAN` | `NOT NULL DEFAULT false` |
| `position` | `INTEGER` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `UNIQUE(recipe_id, position)`

### `recipe_additionals`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE CASCADE` |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `amount_g` | `NUMERIC(7,1)` | `NOT NULL` |
| `duration_min` | `INTEGER` | nullable |
| `position` | `INTEGER` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `UNIQUE(recipe_id, position)`

### `recipe_mashings`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE CASCADE` |
| `duration_min` | `INTEGER` | `NOT NULL` |
| `temperature_c` | `NUMERIC(4,1)` | `NOT NULL` |
| `position` | `INTEGER` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `UNIQUE(recipe_id, position)`

### `recipe_fermentations`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE CASCADE` |
| `duration_days` | `INTEGER` | `NOT NULL` |
| `temperature_c` | `NUMERIC(4,1)` | `NOT NULL` |
| `position` | `INTEGER` | `NOT NULL` |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `UNIQUE(recipe_id, position)`

### `brews`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `owner_id` | `BIGINT` | `NOT NULL`, FK → `users(id)` `ON DELETE CASCADE` |
| `recipe_id` | `BIGINT` | `NOT NULL`, FK → `recipes(id)` `ON DELETE RESTRICT` |
| `name` | `VARCHAR(200)` | `NOT NULL` |
| `status` | `VARCHAR(20)` | `NOT NULL DEFAULT 'planned'`, see CHECK below |
| `actual_og` | `NUMERIC(4,3)` | nullable |
| `actual_fg` | `NUMERIC(4,3)` | nullable |
| `actual_abv` | `NUMERIC(4,2)` | nullable |
| `actual_ibu` | `NUMERIC(5,1)` | nullable |
| `actual_ebc` | `NUMERIC(5,1)` | nullable |
| `actual_volume_l` | `NUMERIC(6,2)` | nullable |
| `notes` | `TEXT` | nullable |
| `brewed_at` | `TIMESTAMPTZ` | nullable |
| `completed_at` | `TIMESTAMPTZ` | nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |
| `updated_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `CHECK (status IN ('planned','brewing','fermenting','conditioning','completed','abandoned'))`

### `brew_events`

| Column | Type | Constraints |
|---|---|---|
| `id` | `BIGINT` | PK, `GENERATED ALWAYS AS IDENTITY` |
| `brew_id` | `BIGINT` | `NOT NULL`, FK → `brews(id)` `ON DELETE CASCADE` |
| `kind` | `VARCHAR(30)` | `NOT NULL`, see CHECK below |
| `occurred_at` | `TIMESTAMPTZ` | `NOT NULL` |
| `note` | `TEXT` | nullable |
| `payload` | `JSONB` | nullable |
| `created_at` | `TIMESTAMPTZ` | `NOT NULL DEFAULT now()` |

Constraint: `CHECK (kind IN ('note','gravity_reading','temperature_reading','dry_hop','racking','bottling','sampling','other'))`

---

## Indexes

Beyond primary-key indexes (implicit on every `id`) and the UNIQUE constraints listed above, the following explicit indexes are created:

- `users(email)` — `UNIQUE` (already from the column constraint; called out here for completeness as the login lookup path).
- `sessions(user_id)` and `sessions(expires_at)` — defined in [ADR 0003](../adr/0003-authentication-sessions.md); listed here for cross-reference only.
- `recipes(owner_id, name)` — non-unique; "list / search a brewer's recipes". Same name across owners is allowed; per-owner uniqueness is a soft rule enforced in the UI, not the DB.
- `recipe_grains(recipe_id, position)` — `UNIQUE`
- `recipe_yeasts(recipe_id, position)` — `UNIQUE`
- `recipe_hops(recipe_id, position)` — `UNIQUE`
- `recipe_additionals(recipe_id, position)` — `UNIQUE`
- `recipe_mashings(recipe_id, position)` — `UNIQUE`
- `recipe_fermentations(recipe_id, position)` — `UNIQUE`
- `brews(owner_id, status)` — "what's brewing right now for user X?"
- `brews(recipe_id)` — "how many times has this recipe been brewed?"
- `brew_events(brew_id, occurred_at)` — primary access pattern: replay the timeline of a brew.

---

## Schema Migration Strategy

Migrations are managed by **Alembic** against the SQLAlchemy 2.0 models in `apps/api`. The initial migration is generated from the models defined to match this spec (`alembic revision --autogenerate -m "initial schema"`) and then hand-edited where autogenerate misses details — most commonly the `CHECK` constraints on `brews.status` and `brew_events.kind`, the composite `UNIQUE(recipe_id, position)` indexes, and the `IDENTITY` clause on primary keys.

Future schema changes follow the same flow:

1. Modify the SQLAlchemy models.
2. Run `alembic revision --autogenerate -m "<change>"`.
3. **Inspect and edit the generated migration.** Autogenerate is a starting point, not the source of truth.
4. Apply with `alembic upgrade head`.

The revision history under `apps/api/alembic/versions/` is the source of truth for production schema state. If autogenerate and the revision history disagree, the revision history wins and the models are corrected to match.
