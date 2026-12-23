# Office Hours — Design System ("The Correspondence Desk")

## 1. Visual Metaphor & Anti-Patterns
Office Hours is designed like a calm, physical correspondence desk and letter-sorting office.
- **Avoided:** Generic SaaS gradients, glassmorphism, neon glows, left sidebar navigation, rounded-everything white cards on grey, emoji.
- **Adopted:** Ruled-paper surfaces, 1px border rules, perforated letter cards, paper-clip evidence margin notes, rotated mono ink stamps, and folder-tab navigation.

## 2. Color Tokens (`src/css/themes.css`)

### Light ("Paper")
| Token | Hex | Role |
| --- | --- | --- |
| `--bg-paper` | `#F4EFE6` | Primary paper surface |
| `--bg-paper-deep` | `#EAE2D3` | Tab strip, table headers, deep callouts |
| `--bg-paper-elevated` | `#FAF7F1` | Letterhead, sheets, dialogs |
| `--ink` | `#1B1A17` | Primary text |
| `--ink-soft` | `#57534A` | Secondary metadata |
| `--rule` | `#CFC5B1` | 1px divider rules |
| `--accent-vermilion` | `#D6401F` | Primary buttons, urgent holds (white text `#FFFFFF` = 4.8:1 AA) |
| `--accent-vermilion-ink` | `#B32E10` | Vermilion text on light paper (5.4:1 AA) |
| `--accent-blue` | `#1F3A5F` | Informational callouts, evidence clips (9.9:1 AAA) |
| `--accent-mustard-ink` | `#7A5400` | Held stamp ink on `--accent-mustard-bg` |
| `--accent-moss` | `#2F593B` | Success / delivered / WhatsApp badge (5.5:1 AA) |

### Dark ("Night Desk")
Warm near-black `#17150F` (`--bg-paper`), `#211E16` (`--bg-paper-deep`), `#EDE6D6` (`--ink`), with lightened accents (`#E55B3C`, `#8EB6E6`, `#E5B542`, `#72B384`) verified for WCAG 2.2 AA contrast.

## 3. Typography (`src/css/tokens.css`)
- **Display / Headings:** `Fraunces` (optical size, soft) with `Georgia` fallback.
- **Body:** `Instrument Sans` with system sans-serif fallback.
- **Identifiers / Timestamps / Stamps:** `IBM Plex Mono` with `ui-monospace` fallback, `font-variant-numeric: tabular-nums`.
- **Fluid Scale:** `clamp()` tokens from `--text-xs` to `--text-2xl`.

## 4. Channel Identity & Ink Stamps (`src/css/components.css`)
Never rely on color alone:
- **Gmail:** Rectangular envelope-flap stamp (`EMAIL`) + envelope icon.
- **WhatsApp Business:** Pill/circular postmark (`CHAT`) + speech-bubble icon.
- **Ink Stamps:** Uppercase, `IBM Plex Mono`, `-1.2deg` rotation, icon + text + distinct border styles (`dashed` for `HELD`, `solid` for `APPROVED`/`DELIVERED`, `double` for `QUEUED`/`ACCEPTED`, `dotted` for `UNKNOWN`).

## 5. Layout & Responsiveness (`src/css/layout.css`)
- Top sticky **Letterhead** with instructor name, course code, global **Pause everything** lever, theme toggle, and sign-out.
- Horizontal **Folder Tabs** on desktop (`>= 761px`) with `ArrowLeft`/`ArrowRight` keyboard support; fixed bottom **Index Strip** on mobile (`<= 760px`) with `44px` minimum touch targets.
- Asymmetric **Letter + Margin** 2-column grid (`1.55fr / 1fr`) that stacks cleanly at `360px`.
