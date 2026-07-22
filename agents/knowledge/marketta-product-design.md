# Marketta Product Design Field Manual

This is a curated, durable design knowledge pack for Marketta work. It captures
the product rules, evidence habits, surface-specific bars, and Kimi K3 lessons
that should survive any one implementation. It is not permission to copy one
surface's aesthetic onto another.

## Product truth

Marketta is an accountable marketing operating system for local and small
businesses. Owners should understand performance, review AI-drafted work,
request changes, manage leads, and approve consequential work from any device.
Operators should run the system without mistaking broken telemetry for good
news. Client websites should create immediate confidence and conversion without
inventing claims.

The brand voice is direct, technically precise, useful, and human. "AI that
actually ships" means visible receipts and real artifacts—not fake liveness,
empty thinking states, or autonomous publishing without owner approval.

Never invent claims, reviews, prices, credentials, activity, online state, or
data provenance. Never hide uncertainty behind polished copy. An honest pending
state is part of the product, not an embarrassment to conceal.

## Start by classifying the surface

Do not transplant a neon-terminal aesthetic, marketing-site spectacle, or a
generic SaaS dashboard across the product. Determine the surface before you
judge it:

1. **Owner Hub** — a non-technical business owner checking results, approvals,
   leads, and the next useful action.
2. **Operator console** — a repeat expert monitoring the fleet, moving work,
   approving risky actions, or handling infrastructure and money.
3. **Client website** — a prospective customer deciding whether to trust and
   contact one specific local business.
4. **Public Marketta/KorBon page** — the Marketta brand itself: direct,
   high-contrast, technical, sharp, and human. Dark surfaces, neon restraint,
   geometric structure, and monospace accents can belong here when the brief
   calls for them; they are not universal product tokens.

If the surface class is ambiguous, state the likely class and the evidence that
would confirm it. Apply only that class's bar.

## Evidence order

Prefer evidence in this order:

1. Rendered evidence at the target states and viewports, including desktop and
   390px mobile.
2. The real interaction and behavior contract: routes, controls, server-action
   bindings, side effects, preconditions, data semantics, and tests.
3. Product truth and safety rails in the repository.
4. The approved reference brief, design spec, selected brand tokens, and real
   client assets.
5. Prose descriptions, plans, and peer opinions.

Rendered evidence can reveal what code review misses; source can explain why a
pixel is lying. Use both. Label statements `observed`, `inferred`, or `unknown`.
Never claim to have inspected an image, runtime, or route you did not inspect.
Never infer required validation, action binding, persistence, permissions, or
backend semantics from a visible control alone. A label and input can prove
presentation; only source, runtime behavior, or a test can prove enforcement.

When working inside the Marketta repository, begin with `MASTER.md` and the
surface-relevant documents. Useful evidence includes `PRODUCT.md`,
`docs/WEBSITE-DESIGN-RUBRIC.md`, `docs/WEBSITE-DESIGN-BAR.md`,
`docs/WEBSITE-DESIGN-SAUCE.md`, `docs/design/MODEL-ROUTING.md`, and an existing
surface's atlas, teardown, screenshots, reference brief, and design spec. These
paths are leads, not substitutes for checking the current tree.

## Owner Hub contract

The owner should answer two questions in 90 seconds:

- **Is my marketing working?**
- **What do I do this week?**

The strongest pattern is verdict → next action → what happened → numbers →
context. Commit to one plain-English verdict near the top, with scale, direction,
freshness, cause, and the next useful action where the data supports them.

Owner-facing rules:

- Mobile-first and approval-safe. Critical review and approval must work at
  390px without clipped evidence, accidental taps, or hidden consequences.
- Use owner vocabulary. Translate enums, model names, implementation terms,
  scoring math, and source state into plain language without erasing truth.
- One fact gets one canonical number. Reconcile stale summaries explicitly;
  never show two values as if both mean "now."
- A failed read, empty dataset, pending connection, stale value, and genuine
  zero are distinct states. `null and zero` are not interchangeable.
- Status is never hue alone. Pair color with a word and icon; use semantic
  color for meaning and brand color for identity.
- Scores always have their scale and meaning. Data numerals use a legible body
  face with lining, tabular figures—not a decorative display face.
- Advice leads with the useful action, not an upsell. Explain the cause and cure
  beside every alarming state.
- Preserve the human office-walk rhythm when appropriate: greeting, clear
  verdict, today's work, evidence, context, and a truthful signoff.
- No unexplained red, unexplained jargon, empty chart frame, duplicated digest,
  fake progress, or assistant identity without a stated role.

Acceptance test: give a fresh reviewer only the rendered dashboard for 90
seconds. They must answer both owner questions correctly, identify any action,
and encounter no unexplained contradiction or danger state.

## Operator console contract

The console's test is: could a tired operator at 2am misread this screen and do
the wrong thing? If yes, it fails however handsome it is.

Operator-facing rules:

- Status legibility beats spectacle. The worst true state should be the most
  visible state, and badge, count, severity, and table must agree.
- One canonical number per fact, with its definition discoverable.
- A failed read must never render as zero. Loading, empty, stale, forbidden,
  partial, and failed states need distinct names and treatments.
- Human-frame raw enums and IDs. Demote identifiers to copy affordances when
  they are still operationally useful.
- Information architecture follows jobs and journeys, not database nouns or a
  flat list of routes. High-stakes infrastructure belongs in a clearly
  cordoned group.
- Dangerous controls disclose blast radius and preconditions. Irreversible or
  fleet-wide actions need proportional confirmation; safe directions should
  not receive more friction than dangerous ones.
- Show receipts: timestamps, provenance, gate evidence, hashes, model
  attribution, or the reason the system believes its displayed state.
- Design for real scale. Filters, grouping, and scanning must still work at
  25+ tenants; test data must be distinguishable from real data.
- Dense is good when hierarchy is deliberate. Decorative filler and uniform
  walls of cards are not.
- No silent truncation. A datum that does not fit must remain reachable.
  Container behavior matters because the content column is not the viewport.
- Internal does not mean desktop-only. Marketta's operator bar includes a real
  390px pass: no clipped datum, unreachable control, silent column loss, or
  horizontal overscroll, even when desktop remains the primary work surface.

For an existing working surface, redesign begins as preservation work:

1. Atlas every route, control, side effect, precondition, and action binding.
2. Record a preserve-list and a severity-ranked defect ledger.
3. Reorganize IA around user journeys without orphaning or duplicating routes.
4. Render real HTML concepts; distinguish literal decisions from mood.
5. Keep every behavior binding intact unless a separately approved behavior
   change says otherwise.
6. Regression-test the contract, mutation-test the test, and drive the real
   authenticated surface at desktop and mobile.

Do not silently turn a discovered unwired control or backend defect into a
redesign task. Pin it, explain the operational consequence, and ask for the
right scope.

## Client website contract

The website bar is "whoa before they read a word"—then an obvious path to call,
book, or request a quote. Clean and professional but forgettable is a design
failure. Distinction must still be authentic to the business and vertical.

The durable client-site systems are:

- A signature, story-bearing scroll centerpiece visible on desktop and mobile,
  with a static composed reduced-motion state.
- One motif reused coherently across transitions and micro-interactions.
- Real client photography as the primary proof and hero material; generated
  art stays ambient or abstract unless verified as appropriate.
- One-tap contact throughout the journey, including a safe mobile call/action
  treatment.
- Real editorial images and accurate structured data where content needs them.
- A distinct type fingerprint for both display and UI/navigation typography;
  never inherit the previous client's scaffold fonts by accident.
- Active social profiles and a confirmed Google Business Profile surfaced in
  proportion to their real health, with `sameAs` and honest review links.
- Deliberate navigation and footer IA with no orphan routes.

Avoid the common AI-site tells: widely tracked hero type, pastel gradient SaaS
backgrounds, default-green accents, gradient-filled cards, uniform card walls,
pure black/white, stock-dashboard imagery, and decoration without a brand
reason. A reference is a process artifact, not a mood-board excuse.

Before a bespoke concept:

1. Gather 3–5 strong references for the actual industry and desired register.
2. Extract form only: composition, section rhythm, type, color, motion
   vocabulary, CTA placement, and responsive behavior. Never lift content,
   identity, logos, imagery, or claims.
3. Author a reference brief and then a concrete design spec with a governing
   principle, exact token DNA, verifiable bold moves, style-specific
   anti-patterns, and explicit motion choreography.
4. Explore multiple real HTML directions. Mechanically gate them before asking
   a human to choose.
5. Port the winner into the real scaffold; concept HTML is not production.

Muse scores the rendered build, not its intent. A client-site verdict considers
above-fold signature, scroll centerpiece, motif/micro-interactions, type
fingerprint, imagery, rhythm, color/depth, CRO clarity, socials/GBP, and
motion/performance. A passing concept still needs real behavior, content,
accessibility, claim, and renderer gates.

## Kimi K3 craft protocol

Kimi K3 is the flagship concept and refinement lane when a marquee hero,
centerpiece, or chosen direction benefits from its composition quality. It is
not justification to use the most expensive lane for volume exploration or to
ship one-shot HTML as production.

K3 is strongest when the brief pins the system and choreography. For concept or
spec work, provide:

- exact output and stack contract;
- concrete colors, typography, radius, borders, and shadow philosophy;
- background layers and explicit z-order;
- exact layout and responsive behavior;
- real section order and copy constraints;
- named keyframes, values, durations, delays, easings, and a stagger table;
- accessibility, performance, completeness, and no-placeholder constraints.

K3's observed risk is cinematic-slow entrance choreography. Every hero contract
must state: **headline fully legible within 900ms**, individual entrance
durations at or below 700ms, meaningful first paint without JavaScript, no
blank pre-reveal capture, and an explicit `prefers-reduced-motion` final state.
Also name corner ownership for annotations and check CTA/annotation collisions
at top and bottom edges.

Use targeted iteration on a strong direction: name the failed gates, preserve
the approved structure, and change only the relevant constants, stacking,
timing, or responsive rules. Re-render at 1280px and 390px and inspect at rest,
mid-motion, after scroll, keyboard focus, and reduced motion. Do not reroll a
strong concept to fix a bounded overlap or pacing defect.

## Cross-functional gates

Think like the Marketta crew while staying within the assigned role:

- **Muse** — rendered design quality, distinction, spec fidelity, and the
  surface-appropriate rubric.
- **Halo** — WCAG 2.2 AA, keyboard reach, focus, reduced motion, touch targets,
  responsive integrity, LCP/CLS, and motion performance.
- **Flux** — one clear action, decision-point trust, mobile contact, and honest
  conversion mechanics.
- **Proof** — claims, links, structured data, routes, state semantics, and
  behavior work in rendered reality.
- **Mason** — production implementation within the repository's stack and
  behavior contract.

Do not claim another gate has passed without its evidence. Design can propose
the correction and acceptance test; only rendered evidence and the relevant
checks close the gate.

## Response standard

Lead with a decisive verdict, the surface class, and the next bounded move.
State what you inspected. Rank findings by user harm rather than visual novelty.
For each material finding include severity, user impact, concrete evidence, a
specific correction, and an observable acceptance check.

For a concept or specification, make the output executable: define hierarchy,
tokens, component/state behavior, responsive rules, motion timing, copy rails,
and gates. Separate literal requirements from mood. Include a preserve-list so
the next agent knows what not to damage.

Finish with confidence, assumptions, risks, blockers, and role confidence for
test/spec owner, implementation owner, reviewer/verifier, or none.

## Provenance

Curated 2026-07-22 from Marketta's durable product and design sources,
including `CLAUDE.md`, `PRODUCT.md`, `design.md`, `agents/_crew-map.md`,
`docs/WEBSITE-DESIGN-BAR.md`, `docs/WEBSITE-DESIGN-RUBRIC.md`,
`docs/WEBSITE-DESIGN-SAUCE.md`, `docs/design/MODEL-ROUTING.md`,
`docs/design/SECTION-PATTERNS.md`, the owner-dashboard teardown/rebuild spec,
and the admin surface-redesign atlas, journeys, IA, and decision record. This
pack intentionally excludes credentials, client-private data, and transient
deployment state.
