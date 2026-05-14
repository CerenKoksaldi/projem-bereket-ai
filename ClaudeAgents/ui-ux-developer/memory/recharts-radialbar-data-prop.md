---
name: recharts-radialbar-data-prop
description: RadialBar in recharts v3 does not accept a `data` prop — data belongs on RadialBarChart; use fill on datum objects for per-bar colors
type: api-quirk
created: 2026-05-14
---

`<RadialBar data={...}>` causes a TypeScript error in recharts v3 (`Property 'data' does not exist`).
Data is owned by the parent `<RadialBarChart data={...}>`.

To render a gauge with a background track + a colored value arc, put **two entries** in the chart-level
`data` array, each with a `fill` field:

```tsx
const chartData = [
  { name: "value", value: clamped, fill: "hsl(142 76% 36%)" },
  { name: "track",  value: 100,    fill: "hsl(var(--muted))" },
];
<RadialBarChart data={chartData} ...>
  <RadialBar dataKey="value" cornerRadius={7} />
</RadialBarChart>
```

**Why:** recharts picks up `fill` from each datum automatically when no explicit `fill` prop is on
`<RadialBar>`. The second entry (track) renders behind the first because recharts draws in array order.

**How to apply:** always put gauge data on `<RadialBarChart data={...}>`, never on `<RadialBar>`.
