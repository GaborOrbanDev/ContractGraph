# Resolution

The agent writes RDF full of local slugs — `ex:party_northwind`, `ex:role_customer`
— and blank nodes. Resolution turns that into something the store can hold: every
node gets a deterministic URI, and nodes denoting something the store already has
get an `owl:sameAs` to it.

Those look like two jobs. They are one operation at two strengths of evidence.
Both compute a node's *identity key* from its properties; the difference is only
what the key buys you.

| | |
|---|---|
| a strong identifier | two documents mint the same URI, so the mentions already are one node and there is nothing to link |
| weaker evidence | a contract-scoped URI, plus a lookup in the store that may yield `owl:sameAs` |

So there is one rule file, `schema/identity.yaml`; one normaliser, `slug`; and one
entry point, `resolve`.

## The four URI shapes

There are no other cases.

| | |
|---|---|
| the contract, with a number | `{base}contract/ref/{number}` |
| the contract, without one | `{base}contract/doc-{file digest}` |
| any node with a global key | `{base}{segment}/{key}/{values}` |
| anything else | `{contract}/{segment}/{key values, or a content digest}` |

`agent/reg/hrb_214887` is a company that stated a registration number, so any
document stating the same number lands on it. `contract/ref/nw_msa_2026_0148/partyrole/customer`
is a role, which means nothing outside its contract.

**Blank nodes are not a special case.** A `cg:Consideration` has no key, so the
fourth row names it by a digest of its own content — which is also what stops it
from being a blank node. No skolemisation step, no separate code path. Two
considerations a document states identically land on one URI, which is right for a
value object.

The document's own contract is the one nothing in the document points at. A
call-off also names the framework it draws on; that stub is minted by the same
rules, which is how `cg:callsOff` reaches the other document's contract without
any linking at all.

## Keys

Keys are ordered, strongest first, and the first whose parts all resolve wins.
`of` is what the key compares on; the optional `label` says which of those
properties name the URI, for a property that is good evidence but bad in a URI —
an address corroborates a company but has no business in its name.

`uri_segment` lets several blocks share a URI segment. `cg:LegalEntity`,
`cg:NaturalPerson` and `cg:Agent` all use `agent`, so a company minted from a
registration number lands on one URI whichever of the three a document happened to
type it as. The blocks are split for policy, not for naming.

## Linking

Only nodes minted on weak evidence are candidates: a node minted from a
registration number is already on the store's URI for it.

**One match links. More than one links nothing** and is reported for review.
GraphDB runs with `owl:sameAs` inference on, so a wrong link is not a stray edge —
it merges two companies for every query in the repository. Ambiguity ends the
search rather than guessing.

Clusters already joined by `owl:sameAs` count as one candidate. This is what keeps
a chain of documents from deadlocking: once document two links its local Northwind
to document one's global one, the store holds that company under two URIs, both
carrying the same name and address. To document five they would look like two
candidates for one name. They are not two candidates; they are one thing wearing
two names. The representative is the global URI where there is one, so links form
a star rather than a chain through whichever document arrived first.

## People are document-scoped

A company is matched on name *and* registered address, with a registration number
settling it outright. Of a person the ontology records little more than a name, so
linking people would mean merging on a bare name — and in a real corpus that puts
every namesake on one node.

So `cg:NaturalPerson` has `scope: document`, and the same person signing two
contracts is two nodes. Change that block's `scope` to `shared` if you want to ask
which contracts someone signed and can live with the collisions.

## What is not resolution's job

Completeness gaps are left alone. Under the open world assumption an absent triple
is a legitimate state, not a defect — the SHACL shapes report it to the agent
during extraction, and that is where it belongs.

`resolve` touches no network. The caller passes in a snapshot of the store and
loads the result, which is what lets the whole thing be tested without a database.
