# Exhibition frontend implementation handoff

This branch uses the existing FastAPI/Jinja stack, original local SVG artwork, vanilla CSS/JS and the existing server-backed financial/evidence contracts. Do not merge or deploy before the separate validation phase.

## Implemented frontend scope
- Brand mark, local landscape, responsive public home, real stats where the dashboard endpoint is enabled, public information and support, causes/search/filter cards and need details.
- Contribution amount selection, gateway handoff, simulated checkout, receipts, donor portal and impact, coordinator intake and admin work queue.
- Eight original illustrated stage environments, continuous overview path, guided/manual interaction, reduced-motion and non-JS explanatory content; real contribution inspector uses server-rendered recorded/pending flags, not a simulated successful payment or delivery.
- Ledger search, independent Merkle proof path, risk signals, graph, recommendation/General Fund allocation breakdown, trust index, AI auditor and emergency status/evidence.
- Purchase, stock, review, delivery evidence, catalogue, witnesses, notification, public concerns, tax, signature, authentication, voice, price, savings, WhatsApp share styling, live wall, offline field shell and utility views.

## Design decisions and constraints
- Public warm ivory, clay and olive. Staff workspace deep chocolate with amber emphasis. Illustrations are original vector artwork, not photorealistic generated scenes. No fabricated NGO counts, donor totals, testimonials or beneficiary evidence.
- Existing server routes, role authorization, payment/signature verification, ledger and fund logic are retained. Savings presentation changes only markup. No new newsletter or external email service is represented as functional.
- Actual stage selection is inspection, not a new ledger action. Map paths are approximate. Pending states remain visible.
- Some optional features only appear when configured by the existing feature flags. The offline shell cache was versioned in prior work; reconnect and synchronization require validation.

## Testing handoff
The user requested frontend implementation first, then testing. This document does not claim the new commits passed tests. GitHub Actions may trigger automatically on branch pushes. The separate phase must run all regression suites, route/role coverage, payment failure and success in simulation only, actual milestone states, reduced motion, browser/device coverage, keyboard/contrast/overflow, offline queue and reconnection, projector feed failure/recovery, and performance. Review the screenshots against the supplied design references before marking the draft pull request ready.
