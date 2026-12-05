# Anti-Slop Writing Playbook

Practical editing rules for removing machine-written patterns from executive proposals, architecture docs, decks, and technical updates.

## Highest-return cuts

1. **Contrast tics:** Delete every "It's not X, it's Y", "Not just X, but Y", and "Less X than Y" used for rhetorical effect. State Y directly. <!-- prose-lint: ignore -->
2. **Hype and puffery:** Replace *pivotal, testament, underscore, transformative, groundbreaking, comprehensive, robust, seamless, leverage* with the concrete number, date, or mechanism. <!-- prose-lint: ignore -->
3. **Trailing `-ing` significance clauses:** Cut ", highlighting...", ", underscoring...", ", fostering...". Either delete or write a separate sentence containing a fact. <!-- prose-lint: ignore -->
4. **Announcement lines:** Never write "Here are the headline figures:" or "The table below shows...". Put the heading over the content and start immediately with the first fact. <!-- prose-lint: ignore -->
5. **Em-dash glue and emojis:** Use full stops, commas, colons, or parentheses instead of em dashes. Keep emojis out of headings, bullets, and body copy.
6. **Over-corrected restrained templates:** Vary section rhythm and sentence length. Do not repeat the same caveat chip on every card; follow the Pyramid Principle and state the governing frame or limit once at the top.

## Job report structure

For operational handbacks, post-mortems, and deployment updates, use one fixed order:
1. What works now (with verified links or paths)
2. What went wrong and why (with evidence)
3. What was done (counts and concrete changes)
4. What was not checked and why
5. What prevents recurrence

Stop after item 5 with no filler closing.

## Automated checking

Run `python3 tools/prose_lint.py <file>` before publishing human-facing drafts. It flags high-weight cuts, vocabulary watermarks, announcement lines, and passage-level cadence issues.
