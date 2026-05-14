# Skill: Design System

The visual language and component primitives for the platform.

## Foundation

- **Primitives:** shadcn/ui (copied into `components/ui/`, not a runtime dep).
- **Styling:** Tailwind CSS with design tokens as CSS variables.
- **Icons:** Lucide React.
- **Fonts:** system stack + `Inter` (variable) self-hosted via `next/font`.

## Design tokens

Tokens are CSS variables in `globals.css`. Tailwind reads them via the
`hsl(var(--color-name) / <alpha-value>)` pattern.

```css
:root {
  /* color */
  --background: 0 0% 100%;
  --foreground: 222 47% 11%;
  --muted: 210 40% 96%;
  --muted-foreground: 215 16% 47%;
  --border: 214 32% 91%;
  --input: 214 32% 91%;
  --primary: 222 47% 11%;
  --primary-foreground: 210 40% 98%;
  --accent: 210 40% 96%;
  --accent-foreground: 222 47% 11%;
  --destructive: 0 84% 60%;
  --destructive-foreground: 210 40% 98%;
  --ring: 222 47% 11%;

  /* radii */
  --radius: 0.5rem;
}

.dark {
  --background: 222 47% 11%;
  /* ... */
}
```

**Rule:** all color use goes through tokens. No raw hex/Tailwind color literals
(`text-blue-500`) in feature code — only in tokens definitions.

## Typography

| Token | Class | Use |
|-------|-------|-----|
| Display | `text-4xl font-semibold tracking-tight` | Page titles |
| H1 | `text-3xl font-semibold tracking-tight` | Top-level section |
| H2 | `text-2xl font-semibold` | Section |
| H3 | `text-xl font-medium` | Subsection |
| Body | `text-base` | Default body |
| Body Small | `text-sm` | Dense UI, meta |
| Caption | `text-xs text-muted-foreground` | Helper, timestamps |
| Mono | `font-mono text-sm` | IDs, code, numbers |

## Spacing

Tailwind's default 4px scale. Components use multiples of `4` (`gap-2`, `gap-4`, `gap-6`, `gap-8`). Pages use `gap-8` between major sections.

## Component composition

Composite components live in `components/features/<feature>/`. They:
- Compose primitives from `components/ui/`.
- Accept typed props with sensible defaults.
- Have a `data-testid` on the root for testing.
- Export a `Skeleton` variant for loading states (e.g. `ProductCardSkeleton`).
- Are exported via a `index.ts` barrel per feature.

## States to support, always

| State | Treatment |
|-------|-----------|
| Empty | Illustration + 1-sentence explainer + 1 CTA. Never just blank. |
| Loading | Skeleton matching the final layout. No layout shift on resolve. |
| Success | The data. |
| Error | Friendly message + retry button. Log the error to the observability layer. |
| Partial | If the API returns some items + an error for others, surface both. Don't hide. |

## Dark mode

Supported via `class="dark"` on `<html>`. Tokens flip automatically; components
should not branch on dark mode in TS — let the CSS variables do the work.
