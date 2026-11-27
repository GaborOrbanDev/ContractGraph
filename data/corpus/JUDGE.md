# Rubric for judging an extraction against the ground truth

You are comparing two descriptions of the same contract:

- the **extraction**, an RDF graph in Turtle, using minted URIs
- the **ground truth**, a YAML file, using readable slugs

They deliberately do not look alike. Your job is to see past the difference in
notation and judge whether they say the same thing about the document.

## How to match a URI to a slug

A URI corresponds to a ground-truth slug when it **denotes the same thing**, not
when the strings match. `https://example.org/contractgraph/data/agent/reg/hrb_214887`
and `northwind_logistics_group_gmbh` are the same company if the graph attaches
the same `cg:legalName` to that URI as the ground truth attaches to that slug.
Work from the properties, not from the URI text.

The same applies to structure. The ground truth writes a party as
`{role: customer, agent: northwind_logistics_group_gmbh}`; the graph writes a
`cg:PartyRole` node with `cg:roleLabel "Customer"` and `cg:isPlayedBy` pointing at
the company. Those agree.

## What counts as cross-document identity

Two documents are joined when **either** of these holds — they are equivalent, and
neither is better than the other:

1. both mention the entity under **the same URI** (identity settled at minting,
   because both documents state the same registration number), or
2. their two URIs are connected by **`owl:sameAs`**.

So an `expected_identity.global` entry is satisfied by case 1 and an
`expected_identity.same_as` entry by case 2. Do not report a missing `owl:sameAs`
when the two documents already share a URI — that is the stronger outcome, not a
failure.

## What to report, per document

For each of these, list hits, misses and false positives:

- **contract**: type, contract number, title, effective date, term end, and the
  reference to another contract (`cg:callsOff` / `cg:amends` / `cg:fulfils`)
- **agents**: legal name, registered address, registration number, tax identifier
- **parties**: role label, which agent plays it, who represents it and in what capacity
- **obligations**: kind, obligor, obligee, and the substance of the summary
- **considerations and deadlines**: kind, amount, currency, VAT treatment; date, or
  offset with unit and anchor
- **signatures**: who signed, for which role, on what date, at what place
- **identity**: each `expected_identity` entry, satisfied or not, and the
  `must_not_link` entries, violated or not

## How to weigh what you find

- A **fabricated** fact — a value in the graph that the document does not state —
  is the most serious finding. The extraction is instructed never to guess, so a
  placeholder, an inferred date or an invented identifier is a defect, not a
  near-miss.
- A **missing** fact is ordinary. The graph is open-world and the ground truth is
  more complete than any single reading needs to be. Report it, but do not treat
  it as equivalent to a fabrication.
- A **wrongly merged** identity — a `must_not_link` pair that is connected — is as
  serious as a fabrication. The store runs with `owl:sameAs` inference on, so one
  bad link merges two companies for every query in the repository.
- **Paraphrase is fine.** A `cg:obligationSummary` need not use the ground truth's
  words; judge whether it states the same duty. Literal properties — names,
  numbers, addresses, dates — must be verbatim from the document, and the ground
  truth records them as the document writes them.
- **Wording differences in role labels** follow the document. If document 5 calls
  a party "Northwind" rather than "Customer", the graph should say "Northwind".

## Output

A short verdict per section, then one table of every discrepancy with a column
saying whether it is a fabrication, a miss, or a merge error.
