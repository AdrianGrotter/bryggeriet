# UI Conventions — Behavioral Contracts for Redesigns

**Audience:** Claude Design (or any redesigner) working on the Bryggeriet web app at `apps/web/`.

This document captures the **non-obvious behavioral contracts** that every page in this app honors. They are not visible by reading JSX alone — they live in the data flow, the auth model, and the lifecycle state machines. A redesign that violates one of these will look fine but break silently.

When in doubt: visuals are negotiable; behavior is not.

---

## 1. Ownership: read-anywhere, write-only-mine

Any authenticated user can **view** any other user's recipes and brews. Only the **owner** can edit or delete. Concretely:

- List pages (`/recipes`, `/brews`) show *everyone's* resources. Each card has a small **"by {owner_name}"** muted line.
- Detail pages (`/recipes/[id]`, `/brews/[id]`) render the same way for everyone — but compare `getCurrentUser()?.id === resource.owner_id` to derive `isOwner`.
- When **not the owner**, render a compact **amber read-only banner** at the top of the page (`bg-amber-50 border-amber-200 text-amber-900`) saying "Viewing {owner_name}'s recipe/brew — read-only" — and **omit** all mutation controls entirely (no edit, no delete, no status buttons, no inline forms, no add-event form). Hidden, not disabled.
- The edit page (`/recipes/[id]/edit`) `redirect()`s non-owners back to the detail page on entry — defense-in-depth; the API would 403 anyway.

Server Actions wrap 403 responses into a friendly inline error so the UI never surfaces a raw HTTP code. Hide-don't-disable still applies — buttons that a non-owner can't use should not render at all.

## 2. Recipe form serialization is **payload-as-JSON-in-hidden-input**

The recipe create/edit form (`apps/web/app/recipes/recipe-form.tsx`) keeps each child collection (grains, yeasts, hops, additionals, mashings, fermentations) in its own `useState` array. On every render, a `useMemo` builds a `RecipeWrite` payload from all state slices and writes it to:

```tsx
<input type="hidden" name="payload" value={JSON.stringify(payload)} readOnly />
```

The Server Action does `JSON.parse(formData.get("payload"))`. **Reason:** Server Actions can't accept nested form fields (no `grains[0].name` syntax). A redesign must preserve this hidden-input pattern. Flattening child rows into named inputs (`name="grain-1-name"` etc.) will break the action.

The visible inputs onto which the user types are uncontrolled fields with `onChange` handlers that update the state arrays. The hidden input is the only thing the action reads.

## 3. Status-transition gating is **legal-next-state only**

Brews have a strict lifecycle state machine. Status transition buttons render exactly the *legal* next states from `BREW_STATUS_TRANSITIONS[currentStatus]` (defined in `apps/web/lib/brews.ts`):

- `planned` → `brewing | abandoned`
- `brewing` → `fermenting | abandoned`
- `fermenting` → `conditioning | completed | abandoned`
- `conditioning` → `completed | abandoned`
- `completed`, `abandoned` → terminal (no buttons)

Redesigns must not surface a "Mark as completed" button on a `planned` brew. The backend enforces this with a 400, but the UI should never present an option it can't fulfill. Use the helper directly:

```tsx
const next = BREW_STATUS_TRANSITIONS[brew.status];
// next is BrewStatus[]; render exactly these
```

Side effects: when the user transitions to `brewing`, the server auto-sets `brewed_at = now()`. Same for `completed → completed_at`. The UI shouldn't pre-fill those fields; trust the server.

## 4. Numerics are strings, end-to-end

Every numeric brewing value (`target_og`, `actual_abv`, `amount_g`, `temperature_c`, etc.) travels through the wire as a **JSON string**, not a JS `number`. This preserves the backend's `Decimal` precision through `NUMERIC(p,s)` columns (otherwise `1.052` becomes `1.0519999...` after a float roundtrip).

Form inputs are `<input type="text">` (or `<input type="number">` with `step="any"`), but the *value* stays a string. Empty inputs become `null` in the payload — never `""`. No `Number()` conversion in the action body.

Display formatting (e.g. "5.20% ABV") is fine — call `parseFloat` for rendering only, never for roundtripping to the API.

## 5. Units live in column names

Every numeric column carries its unit in its name: `amount_g`, `temperature_c`, `duration_min`, `duration_days`, `target_volume_l`, `alpha_acid_pct`, `priming_sugar_g`, `carb_pressure_bar`, etc. The corresponding UI labels should keep or expand the unit ("Amount (g)", "Boil time (min)") — never strip it ("Amount", "Time"). A bare "Duration" field is ambiguous; "Duration (min)" is unambiguous.

## 6. Server-side fetches go through `serverFetch()`

`apps/web/lib/api.ts` exports `serverFetch(path, init?)`. It:

- Resolves the api base URL from `process.env.API_INTERNAL_URL`
- Forwards the incoming `cookie` header from `next/headers` so the request carries the session
- Sets `cache: "no-store"` so RSC results aren't stale

A direct `fetch()` in a Server Component or Server Action will be **unauthenticated** and 401 on anything except `/api/healthz`. Always use `serverFetch`. Same for `getCurrentUser()`, `getRecipe()`, `listBrews()`, etc. — all built on top of it.

## 7. Auth actions use `forwardSetCookie()`

Login and register Server Actions (`apps/web/app/(auth)/login/actions.ts`, `register/actions.ts`) post to `/api/auth/*` server-side, receive a `Set-Cookie` header from FastAPI, and re-emit it via `cookies().set(...)` so the browser stores it. The helper is in `apps/web/lib/auth-actions.ts`.

A redesign that switches the login form to a client-side `fetch("/api/auth/login")` will break the session round-trip because the browser doesn't see the upstream `Set-Cookie` through Next's same-origin server fetch. Keep the Server Action + forward pattern.

## 8. Status badge colors are fixed

`BREW_STATUS_BADGE_COLORS` in `lib/brews.ts`:

- `planned` — slate
- `brewing` — amber
- `fermenting` — blue
- `conditioning` — indigo
- `completed` — emerald
- `abandoned` — rose

Redesigns can adjust the badge shape (pill, rounded square, etc.) but should reuse this color map. Inventing a new "in-progress = orange" is consistent neither with the model semantics nor with the rest of the app.

## 9. Empty / loading / error states

- **Empty list:** centered headline + body + primary CTA ("No brews yet — start your first one"). Recipe and brew list both follow this shape.
- **Resource not found:** call `notFound()` from `next/navigation` — Next renders the app's 404. Don't render a custom 404 inside the page.
- **Inline form errors:** red alert (`bg-rose-50 border-rose-200 text-rose-900`) above the submit button, populated from `useActionState`'s returned error state.

## 10. Numeric Target ↔ Actual layout (brew detail)

On `/brews/[id]`, the recipe's *target* numbers (OG/FG/ABV/IBU/EBC/volume) and the brew's *actual* numbers are rendered side-by-side in a two-column table. Both come from different fetches (`getBrew(id)` + `getRecipe(brew.recipe_id)`). Missing actuals render as `—`, not as `0` or blank.

A redesign that drops the Target column makes the page much less useful — comparing your brew to its plan is the #1 thing the brew detail page is for.

## 11. `proxy.ts` is cookie-presence only

`apps/web/proxy.ts` (Next 16's renamed middleware) checks for the `bryggeriet_session` cookie's *presence* on every protected route. It does **not** call the API to validate the session — that would add a network round-trip to every page load. Real validation lives in `getCurrentUser()` inside Server Components.

Redesigns shouldn't add their own auth checks at the page level; trust the existing chain (proxy → Server Component → `getCurrentUser()`).

## 12. Use existing shadcn primitives

`apps/web/components/ui/` holds the shadcn baseline: `button.tsx`, `input.tsx`, `label.tsx`, `card.tsx`, `textarea.tsx`. They use `cva` for variants and the `cn()` helper from `lib/utils.ts`. Adding new shadcn primitives is fine; replacing the existing ones with a different design library is not — the migration cost dwarfs the visual upside.

For icons: `lucide-react`. For class-merging: `clsx` + `tailwind-merge` via `cn()`. For class variance: `class-variance-authority`. Don't introduce `@headlessui/react`, `react-aria`, or similar — keep the stack lean.

---

## What a good handoff bundle from Claude Design includes

- Updated JSX for the target page(s), preserving the data shapes (`BrewRead`, `RecipeWrite`, etc.) and the Server Action signatures
- Any new component files under `apps/web/components/ui/*` if shadcn primitives need to be added (not replaced)
- A short note flagging any of the conventions above that the redesign intentionally deviates from, with reasoning

## What a good handoff bundle does NOT include

- New dependencies (other than additive Radix primitives for shadcn)
- Changes to `apps/api/`, `apps/apphost/`, or the data model
- Flattening of nested form fields (see §2)
- Removal of the read-only banner or the owner attribution (see §1)
- Replacement of `serverFetch` with raw `fetch` (see §6)
