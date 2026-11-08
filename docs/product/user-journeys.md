# SourceThread — High-Level User Journeys

Version: 0.1\
Date: 8 November 2026\
Status: Proposed experience sketches for exploration, not fixed screen specifications.\
Related documents: [Product brief](brief.md) · [PRD](prd.md)

## 1. How to use these journeys

The confirmed product direction is private knowledge investigation for individual users, with public signup, cited answers, reports, and a configurable daily question allowance. These journeys propose how that experience could work.

Screen names, controls, and intermediate steps may change during design. Use each journey to discuss user intent, visible outcomes, and recovery before committing to implementation details. Requirement references point to the PRD; they are not a claim that behavior is already implemented.

The recommended starting organization is a private library containing named collections. A conversation has a visible source scope. This is a design proposal, not a finalized data model.

## 2. Journey map

| Journey | User outcome | Related requirements |
| --- | --- | --- |
| J-01 | Create an account and establish a private collection | REQ-001, REQ-002, REQ-013 |
| J-02 | Add knowledge and understand processing status | REQ-003, REQ-004 |
| J-03 | Ask a question and verify the evidence | REQ-005, REQ-007, REQ-009, REQ-013 |
| J-04 | Compare sources and retain a cited report | REQ-006, REQ-007, REQ-012 |
| J-05 | Extend an investigation to the web deliberately | REQ-008, REQ-014 |
| J-06 | Continue a conversation and manage model or memory choices | REQ-009, REQ-010, REQ-011, REQ-013 |
| J-07 | Recover from limits, failures, and cancellation | REQ-003, REQ-009, REQ-013, REQ-014 |
| J-08 | Update or remove knowledge and control retained information | REQ-004, REQ-007, REQ-011, REQ-012 |
| J-09 | Give feedback that supports product evaluation | REQ-015, NFR-001, NFR-007, NFR-008 |

## 3. J-01 — Begin a private workspace

**Intent:** “I want a place to investigate my own material.”

1. The user signs up or signs in.
2. They see an empty private library, a brief explanation of the product, and their question allowance.
3. They create a named collection for a topic.
4. The interface guides them to add a source.

**Success:** The user understands where their knowledge belongs, that it is private, and what consumes their allowance.

**Other paths:** An existing user returns to their collections and conversations. A failed sign-in offers recovery without exposing another account's data.

**Still open:** Identity method, account recovery details, and whether onboarding creates a default collection.

## 4. J-02 — Add documents and web pages

**Intent:** “Make this material available for questions.”

1. The user selects a collection and adds supported files or web page URLs.
2. SourceThread identifies each item and shows its processing state.
3. Ready sources become available for questions; unfinished or failed sources remain visibly distinct.
4. The user can inspect source details and retry a failed item when appropriate.

**Success:** The user knows which sources are searchable and which are missing from the available knowledge.

**Other paths:** Unsupported files, extraction failures, unreachable pages, duplicates, and source limits receive understandable outcomes. The user can work with ready sources while other items process, provided the incomplete scope is clear.

**Still open:** Exact formats, OCR, duplicate behavior, limits, source preview, and automatic refresh. A URL submission does not yet imply unrestricted crawling of the entire website.

## 5. J-03 — Ask and verify

**Intent:** “Answer this question from my material, and let me check it.”

1. The user opens a collection, checks the source scope, and submits a question.
2. SourceThread checks access and allowance, then displays understandable progress.
3. The response appears progressively, with citations presented in a usable form.
4. The user opens a citation to inspect its source and supporting passage or location.
5. The question and outcome are available in conversation history.

**Success:** The user can verify the answer against the cited evidence.

**Other paths:** Insufficient evidence produces an explicit gap and an appropriate suggestion, such as adding a source or requesting web investigation. An ambiguous question may lead to clarification; that follow-up is another submitted question under the confirmed allowance rule. Citation failures must be visible rather than replaced with fabricated references.

**Still open:** Answer presentation, citation navigation, and handling provisional streamed text before final evidence checks.

## 6. J-04 — Compare sources and create a report

**Intent:** “Compare these designs and explain the differences with evidence.”

1. The user selects relevant sources and requests a comparison, optionally naming criteria.
2. The assistant investigates evidence across those sources and identifies gaps or disagreements.
3. It produces a structured comparison with citations, reasoning grounded in the evidence, and explicit limitations.
4. The user can request a report or ask for the comparison as a report in the original question.
5. The report can be retained privately with references to its supporting evidence.

**Success:** The user can verify the comparison and see which conclusions the documents support and which remain uncertain.

**Other paths:** If one source omits a criterion, the report marks the information as missing. Conflicting claims are attributed rather than silently blended. A new request to generate or revise a report is another submitted question; simply saving an existing result is proposed to be a non-inference action.

**Still open:** Report storage, export formats, editing behavior, and treatment of citations after source changes.

This is the primary demonstration journey. Architecture documents are the initial example; the same interaction should be applicable to other subjects.

## 7. J-05 — Request web investigation

**Intent:** “My saved material is incomplete; investigate additional web sources.”

1. The user requests web investigation in their question or through an explicit control.
2. The assistant searches or follows links within the configured boundaries and run budget.
3. It compares findings with the saved knowledge and identifies the external sources used.
4. The answer or report cites those sources and notes inaccessible material or unresolved gaps.
5. A proposed optional action lets the user save useful discoveries into their collection.

**Success:** The user understands what came from their knowledge and what was found externally.

**Other paths:** Search failure, inaccessible pages, conflicting evidence, or execution limits yield a visible partial outcome or failure. Web content does not gain authority to change the user's permissions or request unrelated actions.

**Still open:** Search provider, link depth, domain controls, fetched-content retention, and whether web enablement applies to one question or a conversation. Browsing remains tied to user intent; enabling it once must not silently establish an undefined permanent permission.

## 8. J-06 — Follow up, choose a model, and manage memory

**Intent:** “Continue this investigation without repeating everything.”

1. The user reopens a conversation and asks a follow-up.
2. The assistant uses relevant conversation context within the selected source scope.
3. The user can keep Auto selection or choose an available model for a subsequent question.
4. The result identifies the model used. Context continuity should remain understandable across model changes, without promising identical answers or capabilities.
5. If cross-conversation memory is enabled under the eventual policy, the user can inspect and remove retained information.

**Success:** Follow-ups remain coherent, model behavior is transparent, and retained information stays under user control.

**Other paths:** An unavailable model produces an explicit outcome. Fallback follows a visible policy. Stale or disputed memory can be corrected or removed without treating it as authoritative evidence.

**Still open:** Memory enablement, correction semantics, source-scope changes, context summarization, and fallback interaction.

Each submitted follow-up counts separately toward the daily question allowance.

## 9. J-07 — Understand limits and recover

**Intent:** “Tell me what happened and what I can do next.”

1. Before submission, the user can see their remaining allowance.
2. If it is exhausted, the interface explains the limit and reset time; it does not start an unauthorized model run.
3. During an active run, the user can request cancellation.
4. If processing or generation fails, the interface shows the outcome and any valid partial result without presenting it as complete.
5. The user can retry or resume when supported, with the effect on allowance made clear.

**Success:** The system neither hides failures nor invites users into unexplained repeated charges or duplicated work.

**Other paths:** Browser disconnect, process restart, provider outage, or partial generation may require different recovery behavior. A disconnected browser must not be treated as proof that backend work stopped; the eventual policy must make the run's status clear.

**Still open:** Exact default allowance, reset boundary, refunds for failed requests, regeneration rules, reconnect behavior, and cancellation accounting. A UI cancellation request does not promise reversal of provider costs already incurred.

## 10. J-08 — Update and remove retained information

**Intent:** “Keep my knowledge current and control what is retained.”

1. The user refreshes, replaces, or removes a source.
2. SourceThread shows the update status and when the new version is available.
3. New retrieval excludes removed material and uses the applicable source version.
4. Existing citations identify their version or clearly state that the underlying evidence is no longer available, according to the eventual retention policy.
5. The user can manage conversation history, reports, and longer-term memory through explicit retention controls.

**Success:** Source changes do not silently produce misleading citations or allow deleted material to reappear in new answers through stale retrieval or caches.

**Other paths:** Refresh failure must not silently label an old source as current. History and reports may contain previously generated content; the interface must explain the scope of a deletion action.

**Still open:** Hard deletion timing, history and report retention, backups, derived-memory cleanup, and version storage. These rules must be specified before implementing deletion, not inferred from a button label.

## 11. J-09 — Flag a problem and learn from it

**Intent:** “This answer is unsupported or unhelpful; make that visible.”

1. The user flags an answer or citation and optionally describes the problem.
2. The system associates the feedback with the relevant answer and configuration under the defined privacy policy.
3. The maintainer investigates whether the problem arose from sources, retrieval, model behavior, memory, tools, or presentation.
4. Suitable cases become evaluation examples after permission and data-handling requirements are satisfied.

**Success:** Feedback can lead to a measurable improvement without assuming that private user content is freely available for inspection or evaluation reuse.

**Still open:** Feedback controls, diagnostic access, redaction, consent, and retention.

## 12. Proposed interface areas

The journeys suggest these areas; they do not require separate screens for each:

- Library and collections, including source status and management.
- Investigation conversation, including source scope, model choice, progress, allowance, and citations.
- Source/evidence inspection.
- Saved reports and conversation history.
- Account, usage, and memory controls.

A maintainer's model configuration, evaluation, and operating tools can be designed separately. We have not committed to building a full administration dashboard.

## 13. Validation before detailed design

Walk through these journeys with a small representative corpus and example questions. Check whether the source scope, evidence navigation, web permission, failure states, and allowance are understandable. Include an empty collection, a failed source, a comparison with missing evidence, a conflicting source, an exhausted allowance, and an interrupted run.

Revise the PRD when the walk-through reveals a product decision. Use architecture experiments to answer technical uncertainties; do not force the user to decide implementation details that can be evaluated directly.
