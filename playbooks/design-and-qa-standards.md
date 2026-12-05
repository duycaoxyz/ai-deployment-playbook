# Design, Show-Don't-Tell, and QA Standards

Rules for shipping interfaces, dashboards, decks, and executive briefs that humans actually read and that pass automated accessibility and mobile checks.

## Visual-first rules

1. **Every key number becomes a visual.** Use horizontal bars for comparisons, paired bars for before/after, box-and-arrow SVGs for workflows, timelines for milestones, and big-number cards with status chips.
2. **Cut prose by at least 60%.** Keep visible paragraphs under 12 words outside `<details>`. Labels stay 1 to 5 words in sentence case.
3. **Hide detail without deleting it.** Move methodology, caveats, sources, and wide reference tables into `<details><summary>...</summary>`.
4. **Dyslexia-friendly type by default.** Body text 17 to 18 px, line height 1.5 to 1.6, line length <= 60 ch, left-aligned, sans-serif, no italics, no ALL CAPS labels.
5. **Inline SVG over heavy chart libraries.** Draw clean, accessible inline SVGs (`role="img"` + plain-English `aria-label`) with zero third-party CDNs.

## Anti-slop UI bans

- No purple/blue AI gradients, glowing orbs, dot-grid backgrounds, or glassmorphism cards (blurred sticky navbars excepted).
- No tracked-out ALL-CAPS eyebrow labels above headings.
- No fake testimonials, invented stats, or fake terminal mockups.
- Self-host fonts (`@font-face` + `font-display: swap`); never leak visitor IPs to third-party font CDNs.
- Every color and font flows through `:root` CSS custom properties with WCAG AA contrast (>= 4.5:1 body, >= 3:1 large text) in both dark and light themes.

## Mobile-first 390 px failure-prevention checklist

- Include `<meta name="viewport" content="width=device-width, initial-scale=1">`.
- Use `100dvh` (never `100vh`) and `overflow-x: clip` (never `overflow-x: hidden`, which breaks `position: sticky`).
- Use `clamp()` on all display headings (`h1` to `h3`) so headlines never cause horizontal overflow.
- Never place inline `display: flex`, `display: grid`, or fixed `width: Npx` on layout containers.
- Enforce `>= 44x44 px` touch targets on all buttons, links, and toggles.
- Stack 3+ column data tables into labelled cards (`td[data-label]`) at `<= 640 px`.

## Non-destructive restyle protocol

When upgrading an existing working application:
1. Inventory all sacred elements (`id`, `data-*`, `<script>`, form names, JS selectors) before touching CSS.
2. Ship visual upgrades in a single override stylesheet (`restyle.css`) loaded last, so removing one `<link>` cleanly reverts everything.
3. Gate every release on automated Playwright/axe-core QA at `390 px`, `768 px`, and `1440 px` (no horizontal overflow, console errors, failed requests, or serious axe violations; CLS <= 0.1).
