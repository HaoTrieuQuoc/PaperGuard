# PaperGuard design system

Source of truth for values: [`src/styles/tokens.css`](src/styles/tokens.css). This file explains the choices.
Direction from UI UX Pro Max (`--design-system "academic document review tool dashboard"`, density 8, variance 3,
motion 2), adapted where noted.

## Direction

- **Product:** a review desk for lecturers checking student LNCS papers: upload, a class ledger, then one paper at
  a time with the PDF beside the findings.
- **Style:** Minimalism / Swiss: grid, high contrast, no decoration that does not carry information.
  The paper (the PDF page) is the visual centre; the UI around it stays quiet.
- **Density:** dashboard-dense. 4 px spacing base, 14 px body text, tables with tabular numbers.
- **Motion:** subtle only (≤ 200 ms colour/opacity transitions, no entrance choreography); `prefers-reduced-motion`
  turns it off.

## Colour

| Role | Token | Light | Notes |
|---|---|---|---|
| Brand | `--brand` | `#1E3A5F` scholarly navy | sidebar, logo |
| Highlight | `--gold` | `#B7791F` citation gold | used sparingly (active marks) |
| Action / link | `--accent` | `#2350B8` | 7:1 on white |
| Canvas | `--bg` | `#F5F4EF` warm paper | page background |
| Surface | `--panel` | `#FFFFFF` | cards, tables |
| Text | `--ink` / `--ink2` / `--muted` | `#172033` / `#2F3A4E` / `#5E6778` | muted still ≥ 4.5:1 |
| Lines | `--line` / `--line-strong` | `#E4E0D6` / `#CFCABD` | |
| Status | `--error`, `--warning`, `--ok`, `--info` (+ `-soft`, `-border`, `-ink`) | | always paired with a word or icon, never colour alone |

Dark mode is a full second set under `:root[data-theme="dark"]`; `index.html` sets `data-theme` before the first
paint from the saved choice or the OS setting. Module-specific names (`--ref-*` in `refs.css`) are aliases of the
status tokens, so both themes follow one switch.

Evidence colours drawn **on the PDF page** (pins, crop outlines) stay fixed (`SEV_HEX` in `src/issues.ts`), because
the page is white in both themes and the server draws the same colours into the crop images.

## Typography

- **UI / body:** Inter (400–800). **Headings that quote the paper (titles):** Source Serif 4. **Code/IDs:** system mono.
- UI UX Pro Max proposed Crimson Pro + Atkinson Hyperlegible. Atkinson has no Vietnamese subset (latin, latin-ext
  only), and the whole UI is Vietnamese, so the existing Inter + Source Serif 4 pair (both with Vietnamese) stays.
- Scale: `--text-xs` 11.5, `--text-sm` 12.5, `--text-base` 14, `--text-md` 15, `--text-lg` 18, `--text-xl` 22 px.
  Nothing below 11.5 px.

## Spacing, radius, elevation

- Spacing: `--space-1…8` = 4, 8, 12, 16, 20, 24, 32 px.
- Radius: `--radius-sm` 6 for controls, `--radius` 8 for cards, `--radius-full` for pills.
- Shadows: `--shadow-xs` / `--shadow` only; elevation is mostly borders. `--shadow-lg` for popovers.
- Focus: `--focus-ring` on every interactive element; never removed.

## Components (where they live)

| Component | File | Rule |
|---|---|---|
| App shell, sidebar | `components/layout/Sidebar.tsx`, `styles/app.css` | one nav list generated from `JOB_TABS` (`labels.ts`) |
| Theme switch | `components/ui/ThemeButton.tsx` | icon button with a Vietnamese `aria-label` |
| Upload strip | `components/home/UploadPanel.tsx`, `styles/home.css` | one primary action ("Thẩm định bài") |
| Class ledger | `components/home/SubmissionLedger.tsx` | counts in tabular numbers, severity as text + colour |
| PDF viewer | `components/PageViewer.tsx` | shared by Format and Consistency; pins numbered, not colour-only |
| Issue cards | `components/FormatTab.tsx`, `FieldsPanel.tsx`, `styles/review.css` | number, severity word, one-line message, evidence crop |
| References table | `components/ReferencesTab.tsx`, `styles/refs.css` | status chip = word + colour |
| Overview | `components/Overview.tsx`, `styles/overview.css` | per-module summary, links into each tab |

## Rules

1. No raw hex in components or page CSS: use a token (add one to `tokens.css` if a role is missing).
2. Status is never colour alone: a word ("Bắt buộc sửa", "Nên sửa", "Gợi ý") or a number goes with it.
3. No emoji as icons; inline SVG (stroke 2, `currentColor`, `aria-hidden`).
4. Click targets ≥ 32 px high on desktop; visible hover and focus states.
5. Page-only CSS (`home.css`, `overview.css`) is imported with `?inline` and mounted with its component, so its
   class names cannot leak into other pages.
