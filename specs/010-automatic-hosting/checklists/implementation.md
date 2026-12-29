# Implementation Requirements Checklist: Automatic Hosting

**Purpose**: Are the requirements complete and clear enough to build from? It does not say that anything works.
**Created**: 2026-12-28
**Feature**: [spec.md](../spec.md)

**Note**: `[x]` means that a reviewer finds the requirement well written. Boxes belong to the reviewer, and stay empty until then.

## Functional

- [ ] CHK001 Is it defined for every state of an order what the owner of a store reads? [Completeness, Spec §US3]
- [ ] CHK002 Is "a place" defined so that two people would count the same number? [Clarity, Spec §FR-906, Data Model §servers.most]
- [ ] CHK003 Is it defined who comes first when several owners wait? [Coverage, Spec §Edge Cases]
- [ ] CHK004 Is it defined what is offered with 3, 4, 5, and 6 months when you have no plan of that length? [Gap, Research §R12]

## Payment Correctness

- [ ] CHK005 Is it listed which payments count, and which never do? [Completeness, Spec §FR-901, §FR-903]
- [ ] CHK006 Is it defined how a payment in another currency reaches the book? [Coverage, Spec §Assumptions]
- [ ] CHK007 Is the rounding of the share defined? [Clarity, Gap, Spec §FR-904]

## Financial Safeguards

- [ ] CHK008 Are all six conditions before an order defined so that each can be false alone? [Measurability, Spec §FR-913]
- [ ] CHK009 Is it stated what happens while a limit or the share is missing? [Completeness, Spec §FR-928]
- [ ] CHK010 Is it clear that a yes of the owner cannot replace missing money? [Consistency, Spec §FR-929]
- [ ] CHK011 Is it defined which price, period, and taxes count? [Clarity, Spec §FR-910, Research §R5]
- [ ] CHK012 Is it defined when a month begins for the highest monthly sum? [Ambiguity, Spec §FR-928]
- [ ] CHK013 Is a refund after the money was used defined? [Edge Case, Spec §FR-927]

## Security

- [ ] CHK014 Is it listed which program may read each secret? [Completeness, Spec §NFR-901, Plan §Security Boundaries]
- [ ] CHK015 Is it defined what somebody can do who took over another server? [Coverage, Plan §Security Boundaries]
- [ ] CHK016 Is it defined how a server's secret is changed later? [Gap]

## Reliability

- [ ] CHK017 Is it defined for each call to the provider whether it may be repeated? [Completeness, Contract hostinger.md]
- [ ] CHK018 Are "gone", "slow", and "full" different and measurable? [Clarity, Spec §FR-906, §FR-922]
- [ ] CHK019 Is it defined what a returning server does with stores that moved? [Coverage, Spec §FR-923]
- [ ] CHK020 Is the loss of the main server clearly outside, and said to the owner? [Scope, Spec §What You Must Know First]

## Infrastructure Limits

- [ ] CHK021 Are limits for a store the same on every server? [Consistency, Spec §FR-918]
- [ ] CHK022 Is the most that visits through the main server can bear known or named as unknown? [Assumption, Research §R1]

## Data Protection

- [ ] CHK023 Is it stated which data reaches other servers, and for how long? [Completeness, Spec §NFR-902, Plan §Constitution Check]
- [ ] CHK024 Do the rules for deleting stay the same as in 004? [Consistency, Spec §FR-920]

## Testing and Deployment

- [ ] CHK025 Is every success criterion measurable without buying anything, or marked otherwise? [Measurability, Spec §SC-905]
- [ ] CHK026 Is the way back described, if hosting is switched off again? [Recovery, Spec §NFR-905]
- [ ] CHK027 Is it listed what must be true before the first real purchase? [Dependency, Plan §Deployment]
