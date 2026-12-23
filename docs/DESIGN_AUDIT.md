> Historical design audit for the JourneyIQ predecessor. The current Casual Flow release retains the workspace design and replaces the public authentication screen.

# JourneyIQ 4.0 — Signal Observatory

## Source and audit
The existing Studio 3.0 project is the source of truth: existing Python HTTP APIs, SQLite session/event/action/audit/import tables, seven rule categories, trained logistic model, opportunity/impact logic, isolated guest mode and all 15 previously implemented pages remain. Baseline regression: 11 tests passed before changes.

Findings: repetitive white cards and vertically stacked grids; basic per-stage bars, no chart-driven filtering; giant inline templating file and layered legacy styles; full dataset repeatedly loaded by seven overlapping HTTP requests; Store.get reconstructed the entire workspace for one ID; no account identity/permissions beyond anonymous workspace isolation; live store allowed out-of-order or repeat actions; session filtering and alert status needed more clarity.

## Creative direction: Signal Observatory
Visual concept: an operations observatory for commerce decision-making. Mineral dark navy, vivid cyan/teal signal, ultraviolet gradients, warm orange anomalies, spacious display typography (Space Grotesk), approachable DM Sans body typography. Data hierarchy uses large primary values, precise labels, restrained glow and atmospheric backgrounds. Visual rhythm: asymmetrical overview bento, interactive stage rail, radial risk breakdown, friction heatmap, opportunity constellation, layered detail drawer, channel-specific workspace pages. Light theme shares the same token system.

Interactions: chart-to-journey drilldown, hover-capable clickable points with keyboard accessible alternatives, animated stage tracks, progressive replay, command palette, responsive drawer, theme/density/motion preferences, validated forms, explicit pending/error states. Reduced-motion always takes precedence.

Data displays use real synthetic/imported session and workflow records. Inferences, uncalibrated risk scores, simulated recovery and what-if results are labelled, not presented as proven real-world outcomes.

Implementation order: backend aggregation/validation and account mode; unified visual tokens and shell; overview and exploratory surfaces; support/workflow views, account/settings and polish; regression tests, render tests and manual-browser checklist.
