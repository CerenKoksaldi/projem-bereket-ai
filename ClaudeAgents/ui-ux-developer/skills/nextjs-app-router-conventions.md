# Skill: Next.js App Router Conventions

How this project structures the Next.js frontend.

## Project layout

```
frontend/
├── src/
│   ├── app/
│   │   ├── layout.tsx           # root layout, providers
│   │   ├── page.tsx             # home
│   │   ├── (marketing)/         # public, no auth
│   │   ├── (app)/               # authed
│   │   │   ├── layout.tsx       # auth-gated layout
│   │   │   ├── products/
│   │   │   │   ├── page.tsx
│   │   │   │   ├── loading.tsx
│   │   │   │   ├── error.tsx
│   │   │   │   └── [productId]/
│   │   │   │       └── page.tsx
│   │   │   └── ...
│   │   └── api/                 # route handlers (only when truly needed; prefer FastAPI)
│   ├── components/
│   │   ├── ui/                  # shadcn primitives
│   │   ├── features/            # feature-scoped components
│   │   └── layout/              # shells, navbars, footers
│   ├── lib/
│   │   ├── api/                 # typed API client
│   │   ├── query.ts             # TanStack Query setup
│   │   └── utils.ts             # cn(), formatters, etc.
│   ├── hooks/
│   ├── stores/                  # Zustand stores (cross-route client state)
│   └── styles/
│       └── globals.css          # Tailwind + tokens
├── public/
├── tests/
│   ├── unit/                    # Vitest
│   └── e2e/                     # Playwright
└── package.json
```

## Server vs. client components

**Server Component (default)** — when:
- Reads data from the API for initial render.
- Doesn't use state, effects, browser APIs, or event handlers.
- Renders something that can be pre-rendered.

**Client Component** (`"use client"` at top) — when:
- Uses `useState`, `useEffect`, `useReducer`, `useContext`, custom hooks that do.
- Has event handlers (`onClick`, `onChange`, …).
- Uses browser APIs (`window`, `localStorage`, …).

Push `"use client"` as deep as possible. A page can be a Server Component with
small client islands inside.

## Data fetching

- **Initial render:** fetch in the Server Component with the typed API client.
- **Client interactivity (filters, pagination, mutations):** TanStack Query.
- Pass a hydrated query client from server to client when you want SSR + client cache continuity.

```tsx
// app/(app)/products/page.tsx — Server Component
import { api } from "@/lib/api";
import { ProductsView } from "./products-view";

export default async function ProductsPage({ searchParams }: {
  searchParams: { q?: string };
}) {
  const initial = await api.products.list({ q: searchParams.q ?? "" });
  return <ProductsView initial={initial} />;
}
```

```tsx
// app/(app)/products/products-view.tsx — Client Component
"use client";
import { useQuery } from "@tanstack/react-query";
// ...client-side filtering/pagination on top of initial data
```

## Route-level UX

Every route has, at minimum:
- `page.tsx` — the happy path.
- `loading.tsx` — Suspense fallback (a real skeleton, not a spinner).
- `error.tsx` — a useful error boundary with a retry.
- A `not-found.tsx` if the route can hit a 404 from the API.

## Naming

- Files: `kebab-case.tsx`.
- Components: `PascalCase`.
- Hooks: `useCamelCase`.
- Boolean props: `isX`, `hasX`, `canX`.
- Event handlers: `onX` (prop) → `handleX` (implementation).

## Imports

- Absolute imports via `@/*` (configured in `tsconfig.json`).
- Group order: 1) Node/std, 2) external packages, 3) `@/...` internal, 4) relative `./...`. Enforced by `eslint-plugin-import`.
