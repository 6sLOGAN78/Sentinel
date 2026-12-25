# Quick Task 261225-qag: Restyle web dashboard with Retool DESIGN.md tokens

**Source tokens:** `.local/design-candidates/www_shadcn_io_design_retool_raw.md` (Retool DESIGN.md from shadcn.io, by Dov Azencot, 2026-05-14)

## Goal

Make the analyst dashboard (`web/`) use the Retool DESIGN.md palette: a dark canvas, a blue primary, near-white ink and hairline-based elevation. Replace the Cormorant Garamond display face with Inter. Behaviour, markup and tests stay unchanged.

## Scope

- `web/src/styles.css` only: token values, the display font, button text colour, radii, and the modal overlay.
- Remove the now-unused Cormorant `@font-face` block and its font files in `web/public/fonts/`.
- No component or page markup changes.

## Token mapping

| Sentinel variable | Old | New | Retool source |
|---|---|---|---|
| `--canvas` | #faf9f5 | #151515 | canvas |
| `--surface` | #fffcf7 | #1d1d1d | between canvas and surface-base |
| `--surface-soft` | #f5f0e8 | #0e0e0e | surface-muted |
| `--surface-card` | #efe9de | #242424 | surface-base |
| `--text` | #141413 | #e9ebdf | ink |
| `--muted` | #625d55 | #b6b8af | muted |
| `--border` | #e2d8cc | rgba(203,204,196,0.18) | hairline, low alpha |
| `--control-border` | #938575 | #6f6f69 | hairline, stronger |
| `--coral` / `--coral-pressed` | #cc785c / #bf6e54 | #518dd2 / #3f7cc0 | primary |
| `--on-primary` (new) | n/a | #151515 | button-primary text |
| `--accent` | #984930 | #8fb8e8 | primary, lighter for text on dark |
| `--accent-wash` | #f2e2d8 | rgba(81,141,210,0.22) | primary wash |
| `--destructive` / `--critical` | #a32f32 / #892b2e | #ff8a80 / #ffb4a8 | error text |
| `--critical-bg` | #f7e0dc | #491f16 | surface-error |
| `--warning` / `--warning-bg` | #714213 / #f5e7cf | #f0c27a / #4a2b11 | surface-warning |
| `--success` / `--success-bg` | #25523a / #e2eee0 | #9fd6b0 / #233427 | surface-success |
| `--muted-bg` | #eee7dd | #2a2a2a | muted surface |
| `--display-font` | Cormorant Garamond | Inter, system-ui, sans-serif | replaces saansFont |

## Tasks

1. Remap the `:root` token block in `web/src/styles.css`. Add `--on-primary`, and point button text at it.
2. Replace the display font: drop the Cormorant `@font-face`, set headings to weight 400, and delete the Cormorant font files.
3. Radii and overlay: 16px radii become 12px (Retool's `xl`). Change the modal overlay from warm brown to neutral black.
4. Verify with `npm run typecheck`, `npm test` and `npm run build` in `web/`.

## Verification

- Tests pass with no edits to any `*.test.tsx`.
- Build succeeds.
- Visual check in the dev server is optional, not required for this task.
