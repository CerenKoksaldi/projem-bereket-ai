# Skill: Accessibility (WCAG 2.1 AA, e-commerce focus)

The floor for every component shipped on this platform.

## Non-negotiables

1. **Semantic HTML first.** A `<button>` for buttons, `<a>` for links, `<form>` for forms, `<table>` for tabular data. ARIA is a patch, not a replacement.
2. **Every image has `alt`.** Decorative → `alt=""`. Meaningful → describe what it conveys. Product images → product name + key descriptor.
3. **Every form control has a `<label>`.** No `placeholder`-as-label. Help text uses `aria-describedby`.
4. **Visible focus indicator.** Tailwind's default focus ring is enabled (`focus-visible:ring-2 focus-visible:ring-ring`). Never `outline: none` without a replacement.
5. **Keyboard reachable.** Tab order matches visual order. No keyboard trap. Modal close on `Esc`.
6. **Color contrast.** Text ≥ 4.5:1, large text ≥ 3:1, UI components ≥ 3:1. Check with the axe panel.
7. **Don't rely on color alone.** Status uses color + icon + text.
8. **Respect `prefers-reduced-motion`.** Disable non-essential animations.

## E-commerce-specific patterns

### Product card
- Whole card is wrapped in a single link to the product detail. The "add to cart" / "save" buttons are inside the link (handle nested-interactive carefully — use a single link element on the card and pull buttons out of it, OR use a `<button>` as the card with role/href semantics).
- Price is announced as a single unit: `<span aria-label="$49.99">$49.99</span>` is unnecessary; just `$49.99`. But sale prices: `<span class="sr-only">Sale price:</span> $39.99 <span class="sr-only">was </span><s>$49.99</s>` so screen readers don't say "39 99 49 99".
- Out-of-stock indication is text + icon + color (e.g. red badge with "Out of stock" label).

### Filters
- Filter sidebar is `<section aria-label="Filters">`.
- Each filter group is `<fieldset>` with `<legend>`.
- Active filters list is keyboard-removable; each "remove" button has `aria-label="Remove filter: <name>"`.

### Search
- Input is `<input type="search">` with a visible label.
- Result count is announced via `aria-live="polite"`.
- "No results" is real text in the DOM, not just an empty list.

### Tables (for data analysis views)
- Use `<table>` with `<thead>`, `<th scope="col">`, `<tbody>`. Don't fake tables with divs.
- Sortable headers: `<th aria-sort="ascending|descending|none">` updated on sort.
- Row selection: each row checkbox has a `<label>` referring to the row's name/title.

### Loading and async updates
- Skeleton screens are `aria-hidden="true"` — they're decorative.
- When data finishes loading, announce major changes via `aria-live="polite"` regions (new result counts, applied filters).
- Optimistic UI: announce success and let the screen reader catch up. On failure, revert and announce the error.

## Checks before "done"

1. **Tab through the page.** Can you reach every interactive thing? Visible focus on each? Esc closes overlays?
2. **Run axe** (browser extension or `@axe-core/playwright` in CI). Zero violations.
3. **Resize to 200%.** Layout reflows, no horizontal scroll, no clipped content.
4. **Screen reader smoke test** (NVDA on Windows, VoiceOver on Mac). Listen to a full page flow.
5. **Color contrast check.** Use the DevTools picker on critical text.
6. **`prefers-reduced-motion` set in OS.** Animations disabled.
