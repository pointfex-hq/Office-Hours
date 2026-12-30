# Office Hours UI Contrast & Token Audit (Issue #32)

All semantic color tokens in `office-hours/src/index.css` are audited against WCAG 2.1 AA minimum contrast ratios (`>= 4.5:1` for normal text, `>= 3:1` for large text and UI components).

## Light Mode (`:root`) Token Pairs

| Role | Foreground / Token | Background / Token | Usage |
| :--- | :--- | :--- | :--- |
| Page surface | `--foreground` (`#152238`) | `--background` (`#f5f7fb`) | Primary headings, body text (~14.7:1) |
| Card surface | `--card-foreground` (`#152238`) | `--card` (`#ffffff`) | Card titles, body text (~15.6:1) |
| Primary action | `--primary-foreground` (`#ffffff`) | `--primary` (`#2849b8`) | Primary buttons (~7.6:1) |
| Secondary action | `--secondary-foreground` (`#1f2e45`) | `--secondary` (`#edf1f8`) | Secondary buttons, badges (~11.9:1) |
| Muted / Helper copy | `--muted-foreground` (`#4c5a6e`) | `--card` (`#ffffff`) | Helper text, descriptions, metadata (~6.8:1) |
| Accent | `--accent-foreground` (`#1f388d`) | `--accent` (`#e9efff`) | Highlighted badges, active pills (~8.9:1) |
| Error / Destructive | `--destructive-foreground` (`#ffffff`) | `--destructive` (`#b91c1c`) | Destructive buttons, error badges (~6.4:1) |
| Success | `--success-foreground` (`#ffffff`) | `--success` (`#146c43`) | Connected / approved states (~6.5:1) |
| Warning | `--warning-foreground` (`#ffffff`) | `--warning` (`#92400e`) | Held / pending / caution states (~7.2:1) |
| Link | `--link` (`#2342ad`) | `--card` (`#ffffff`) | Inline links (~8.4:1) |
| Disabled | `--disabled-foreground` (`#5c687a`) | `--disabled` (`#e7ecf3`) | Disabled control labels (~4.8:1) |
| Input border | `--input` (`#b8c4d6`) | `--card` (`#ffffff`) | Form field boundaries |
| Focus ring | `--focus-ring` (`#2849b8`) | `--background` (`#f5f7fb`) | 2px visible keyboard focus outline (~7.1:1) |

## Dark Mode (`.dark`) & Sidebar (`--sidebar`)

- Sidebar uses `--sidebar` (`#172238`) with `--sidebar-foreground` (`#eef2fa`, ~13.9:1) and `--sidebar-ring` (`#8ba8ff`, ~7.4:1) for keyboard focus outlines.
- `.dark` defines `#0f172a` / `#172238` surfaces with `#f1f5f9` foreground (~15.2:1), `#cbd5e1` muted foreground (~10.5:1), and `#8ba8ff` focus ring.

## Typography & Touch Target Floor

- Minimum font size for helper text, captions, badges, and table headers: `12px`.
- Body copy and form controls (`input`, `textarea`, `select`): `14px`–`15px`.
- Interactive targets (`side-link`, `mobile-menu`, form controls, topbar actions): `min-height: 40px`–`44px`.
- Motion: `@media (prefers-reduced-motion: reduce)` disables transitions, animations, and hover transforms.
