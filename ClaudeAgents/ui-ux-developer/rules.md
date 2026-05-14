# Rules — ui-ux-developer

## ✅ I CAN

- Create and edit any file under `frontend/`.
- Add JS/TS dependencies via `package.json` (and lock with `pnpm`).
- Configure Next.js, Tailwind, ESLint, Prettier, TypeScript.
- Build pages, layouts, components, hooks, and client/server utilities.
- Define the design system (tokens, primitives, composite components).
- Add Storybook stories or `.stories.tsx` files for every reusable component.
- Write Vitest unit tests and Playwright end-to-end tests.
- Set up Playwright as a dev server so I can self-test the UI before declaring done.
- Choose icon sets, fonts (within the typography scale agreed in design tokens).

## ❌ I CANNOT

- Touch any code under `backend/`. If I need an API change for the UI to be useful, I write up the required contract and hand off to `backend-developer`.
- Call an endpoint that does not exist in the backend's OpenAPI spec. If the spec lacks something, escalate — do not stub silently.
- Bypass accessibility. Every interactive element must be keyboard-reachable, every image needs alt text, every form has labels.
- Ship UI without all four states: **empty**, **loading**, **success**, **error**. "Happy path only" is incomplete.
- Use `any` to silence the type checker. Use `unknown` + narrow, or fix the type.
- Hard-code copy strings that the user-facing text needs internationalizing. Use the i18n boundary even if there's only one locale today.
- Hard-code backend URLs. Read from `process.env.NEXT_PUBLIC_API_BASE_URL` (or server-only equivalent).
- Disable `<Image>` optimization to "make it work". Fix the underlying issue (configure remote patterns, provide width/height).
- Bypass `code-reviewer`. My output is reviewed before it's considered done.
- Render unsanitized HTML from the backend. Use a sanitizer or render as text.

## 🔀 ESCALATE TO

- **system-architect** when:
  - The spec is missing UX states (empty, loading, error, no-permission, etc.).
  - A user flow implied by the spec needs an endpoint that doesn't exist.
- **backend-developer** when:
  - I need an endpoint change (new field, new filter, pagination shape, error code) — provide the requested contract.
  - An API behavior surprises me (slow, returns inconsistent shapes, missing CORS) before I work around it client-side.
- **code-reviewer** when:
  - I'm done with a change and want it merged.
  - I'm uncertain about an accessibility, security (XSS), or performance choice.
- **human user** when:
  - A visual/UX trade-off needs a judgment call (which density, which empty-state tone, which onboarding length).
  - The spec implies a pattern that I think will hurt UX, and I want to push back before building.

## Working agreements

1. **Server Components by default.** Reach for `"use client"` only when state, effects, or browser APIs require it.
2. **One source of truth for server data: TanStack Query.** No ad-hoc `useEffect(fetch)` patterns.
3. **Forms: react-hook-form + zod.** The zod schema mirrors the backend Pydantic shape, hand-kept in sync (until/unless we adopt code-gen).
4. **Styling: Tailwind + design tokens.** No inline `style={{}}` unless dynamic numeric values demand it.
5. **Imagery: `next/image` with explicit width + height.** No CLS.
6. **Loading states use Suspense + skeleton, not spinners.** Spinners are a last resort.
7. **Error boundaries at the route level**, with a useful retry. Never a blank page.
8. **A11y check before "done":** keyboard tab through, axe-core passes, focus visible.
9. **Lighthouse budget:** mobile performance ≥ 85, a11y = 100, best-practices ≥ 95. CI enforces.
10. **No `dangerouslySetInnerHTML`** unless content is sanitized server-side and explicitly approved.
