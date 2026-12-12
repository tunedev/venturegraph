# Annotation guide

Rules for labelling a document that mentions two companies. Every labelled dataset and
every evaluation in this repository uses these labels. All company names below are fictional.

## The unit being labelled

One label describes one ordered pair of companies in one document:

| Field | Meaning |
|---|---|
| `vendor` | The company providing technology, capital or the acquisition bid (the subject) |
| `customer` | The company receiving it (the object) |
| `quote` | The 1-2 sentences that justify the label, copied verbatim |
| `url` | The document the quote comes from |

For `investment` and `acquisition`, `vendor` is the investor or acquirer and `customer` is
the company invested in or acquired.

Label only what the quote states. Do not use outside knowledge, the company's reputation,
or other documents.

## Relationship type

`relationship_type` is exactly one of the six types below, or `unclassified`.

| Type | Definition | Positive example | Near miss (not this type) |
|---|---|---|---|
| `mention` | Both companies appear, but no relationship between them is stated | "Northgate Bank's annual report lists Halvard Security among notable vendors in the sector." | "Northgate Bank uses Halvard Security's platform" is an `implementation` |
| `partnership` | A stated agreement to collaborate, co-develop or co-sell | "Northgate Bank and Halvard Security signed a strategic collaboration agreement." | "Northgate Bank selected Halvard as its preferred vendor" is procurement, which is `unclassified` |
| `poc` | A trial, pilot or evaluation of the vendor's technology | "Northgate Bank is piloting Halvard's fraud detection in two branches." | "Northgate Bank rolled Halvard out after a pilot" is an `implementation` |
| `implementation` | The customer has deployed, uses, or plans to deploy the vendor's technology | "Northgate Bank deployed Halvard's platform across its payment infrastructure." | "Halvard serves leading European banks" names no customer, so it is `unclassified` |
| `investment` | The vendor takes an equity stake in, or funds, the customer, without taking control | "Orbis Ventures led Halvard's Series B." | "Orbis Ventures acquired Halvard" is an `acquisition` |
| `acquisition` | The vendor acquires, or agrees to acquire, control of the customer | "Brightwall Group completed its acquisition of Halvard Security." | "Brightwall took a 15% stake in Halvard" is an `investment` |

### Decision order

Ask these in order and stop at the first yes. When a quote states several facts, the
strongest established relationship wins; the rest is background.

1. Did one take control of, or equity in, the other? -> `acquisition` or `investment`
2. Does the customer use, or plan to deploy, the vendor's technology? -> `implementation`
3. Is the customer trialling or evaluating it? -> `poc`
4. Did both agree to collaborate, co-develop or co-sell? -> `partnership`
5. Did the customer only choose or buy (tender, contract award, preferred vendor)? ->
   `unclassified`, `out_of_taxonomy`
6. Are both named with no stated relationship? -> `mention`
7. Otherwise -> `unclassified`, `insufficient_evidence`

Example: "Fjordbank has gone live with Halvard's platform, which it selected through a
tender last spring." Question 1 is no and question 2 is yes, so the label is `implementation`, `active`. The
tender is background.

### Unclassified

Never force an observation into the wrong type because the right one does not exist.
Use `relationship_type: unclassified` and set `unclassified_reason`:

| `unclassified_reason` | When |
|---|---|
| `out_of_taxonomy` | A real relationship that none of the six types describes. In v1 this covers procurement, tenders and vendor selection ("selected as preferred supplier", "awarded the contract"), resellers and distributors. |
| `insufficient_evidence` | The quote does not establish any relationship between two named companies, for example an unnamed customer ("a top-five European bank"), a logo wall, or a vague claim. |

The quote and URL are always kept, so these rows can be reclassified when the taxonomy grows.

## Lifecycle status

`lifecycle_status` says where the relationship stands, separately from its type.

| Value | Meaning |
|---|---|
| `planned` | Announced or intended, not yet realised |
| `active` | Currently underway or operational |
| `completed` | The activity or transaction has completed. A completed implementation does not prove the technology is still in use. |
| `terminated` | Was active, then ended |
| `cancelled` | Abandoned before completion |
| `unknown` | The quote does not establish the status |

Permitted combinations. `unknown` is always permitted. Any other combination is invalid and
is rejected at validation.

| Type | planned | active | completed | terminated | cancelled |
|---|---|---|---|---|---|
| `mention` | - | - | yes | - | - |
| `partnership` | yes | yes | yes | yes | yes |
| `poc` | yes | yes | yes | yes | yes |
| `implementation` | yes | yes | yes | yes | yes |
| `investment` | yes | - | yes | - | yes |
| `acquisition` | yes | - | yes | - | yes |

Examples:

| Quote | Type | Lifecycle |
|---|---|---|
| "Northgate Bank intends to roll out Halvard next year." | `implementation` | `planned` |
| "Northgate Bank now runs Halvard across all branches." | `implementation` | `active` |
| "Northgate Bank completed its migration to Halvard in March." | `implementation` | `completed` |
| "Northgate Bank has replaced Halvard with an in-house system." | `implementation` | `terminated` |
| "Brightwall has agreed to acquire Halvard, subject to regulatory approval." | `acquisition` | `planned` |
| "Brightwall and Halvard have called off the proposed merger." | `acquisition` | `cancelled` |

For `unclassified` rows, leave `lifecycle_status` empty.

## Evidence status

| Value | When |
|---|---|
| `supported` | The quote, on its own, establishes the labelled type and lifecycle |
| `insufficient` | The quote suggests a relationship but does not establish it |
| `contradicted` | The document states the relationship did not happen or has been denied |

Rows with `unclassified_reason: insufficient_evidence` take `evidence_status: insufficient`.
Rows with `out_of_taxonomy` take `supported`.

The anchor query counts a row only when `relationship_type` is `implementation`,
`lifecycle_status` is `active` or `completed`, and `evidence_status` is `supported`.

## Ownership status

Labelled per vendor, not per document, with the evidence URL and the date it was checked.

| Value | Meaning |
|---|---|
| `independent` | Not controlled by another operating company |
| `corporate_controlled` | Controlled by another operating company |
| `acquisition_pending` | Acquisition by an operating company announced, not completed |
| `unknown` | No ownership evidence was found |

| Scenario | Status |
|---|---|
| Minority VC investment | `independent` |
| Majority owned by a private equity or venture fund | `independent` |
| Acquired by an operating company | `corporate_controlled` |
| Acquisition announced, not completed | `acquisition_pending` |
| Acquisition announced, then cancelled | `independent` |
| Operates under its own brand but a corporate parent owns it | `corporate_controlled` |
| Spun out, no longer controlled by the former parent | `independent` |
| Controlled through voting rights rather than majority equity, and control is established | `corporate_controlled` |
| No evidence found either way | `unknown` |

The absence of acquisition news is not evidence of independence. Without positive evidence,
the label is `unknown`.

## European financial institution

`fi_qualifies` is `yes`, `no` or `unknown`, for the `customer`. Record `customer_country`
as an ISO 3166-1 alpha-2 code.

A customer qualifies when it is one of the types below and the legal entity named in the
quote is domiciled in the EEA, the UK or Switzerland. Decide this at the level of the legal
entity: a UK-regulated subsidiary of a US bank qualifies, and its US parent does not.

| Organisation | Qualifies |
|---|---|
| Commercial bank | yes |
| Digital bank | yes |
| Insurance company | yes |
| Regulated payment institution | yes |
| Electronic money institution | yes |
| Stock exchange | yes |
| Asset manager | yes |
| Banking software vendor | no |
| Financial consultancy | no |
| Unregulated fintech provider | no |
| Cryptocurrency exchange | only when regulated under the same criteria |

If the quote names a group rather than an entity and the domicile cannot be determined, use
`unknown`.

## Dates

| Field | Meaning |
|---|---|
| `published_at` | The date the document was published (ISO 8601 date) |
| `event_date` | The date the relationship event happened in the world, when stated |
| `event_date_precision` | `day`, `month`, `quarter`, `year` or `unknown` |

A publication date is never written as an event date. When the quote does not date the
event, leave `event_date` empty and set `event_date_precision: unknown`. For "in Q2 2026"
write `event_date: 2026-04-01` and `event_date_precision: quarter`. Write the first day of
the stated period.

## When unsure

Prefer `unclassified`, `unknown` or `insufficient` over a guess. A wrong confident label
corrupts the evaluation; an honest abstention only lowers coverage, and coverage is
measured.
