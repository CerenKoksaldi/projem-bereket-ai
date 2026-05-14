# Static assets

- `favicon.svg` — site favicon
- `og.svg` — Open Graph preview card source

## OG image conversion

For best social-platform support we serve a PNG version. Generate it once:

```powershell
# any of these works; pick what you have installed
npx --yes @resvg/resvg-js@2 og.svg og.png
# or with Inkscape
inkscape og.svg --export-type=png --export-filename=og.png --export-width=1200
# or via an online SVG→PNG converter
```

Then commit `og.png` next to `og.svg`. The Next.js metadata in
`src/app/layout.tsx` already points at `/og.png`.

Until `og.png` exists, social previews fall back to the title + description.
