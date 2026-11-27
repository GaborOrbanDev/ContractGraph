"""
The test corpus, as text.

Five documents forming one upload chain. They are written as contracts, not as
questionnaires: nothing is set out in a label/value table, because an extraction
agent that only works on documents laid out for its convenience has not been
tested. Every fact the ground truth claims is somewhere in a recital or a clause,
phrased the way a lawyer would phrase it.

What each document is for is recorded in data/corpus/CHAIN.md, not here — this
file is only the prose.

Block grammar, consumed by make_corpus.py:
    ("h",  text)                 heading
    ("p",  text)                 paragraph
    ("c",  number, text)         numbered clause
    ("sig", [signature, ...])    signature block, rendered as a two-column table
    ("pb",)                      page break
"""

NORTHWIND_FULL = (
    "Northwind Logistics Group GmbH, a limited liability company incorporated under "
    "the laws of the Federal Republic of Germany, registered with the Commercial "
    "Register of the Local Court of Hamburg under HRB 214887, having its registered "
    "office at Speicherstadt 14, 20457 Hamburg, Germany"
)
BRIGHTPATH_FULL = (
    "Brightpath Analytics Ltd., a private company limited by shares incorporated in "
    "Ireland under company number IE 645912, having its registered office at "
    "12 Harcourt Street, Dublin 2, Ireland"
)

DOCUMENTS = [

# =========================================================================== #
#  1  Master Services Agreement — the base of the chain
# =========================================================================== #
{
"filename": "01_msa_northwind_brightpath.pdf",
"title": "MASTER SERVICES AGREEMENT",
"reference": "Ref. NW-MSA-2026-0148",
"blocks": [
("p", "This Master Services Agreement, bearing the internal reference "
      "NW-MSA-2026-0148, is made on 15 January 2026."),
("h", "BETWEEN"),
("p", f"(1) {NORTHWIND_FULL}, VAT identification number DE812993457 (the "
      "“Customer”); and"),
("p", f"(2) {BRIGHTPATH_FULL} (the “Supplier”),"),
("p", "each a “Party” and together the “Parties”."),
("h", "RECITALS"),
("p", "(A) The Customer operates a network of freight forwarding and warehousing "
      "operations across northern Europe and wishes to procure data analytics "
      "services on a recurring basis without negotiating a separate contract on "
      "each occasion."),
("p", "(B) The Supplier is engaged in the business of supplying data analytics, "
      "forecasting and optimisation services and has represented to the Customer "
      "that it has the personnel, methods and infrastructure required to provide "
      "those services."),
("p", "(C) The Parties therefore wish to establish the terms on which the Supplier "
      "may be engaged from time to time, it being understood that this Agreement "
      "creates no obligation on the Customer to procure any particular volume of "
      "services and no obligation on the Supplier to perform any work in the "
      "absence of an executed call-off."),
("p", "NOW IT IS AGREED as follows."),

("h", "1. INTERPRETATION"),
("c", "1.1", "In this Agreement, “Call-Off” means a document executed by "
      "both Parties which incorporates the terms of this Agreement and describes a "
      "discrete package of work; “Deliverable” means any report, model, "
      "dataset or software artefact which a Call-Off requires the Supplier to "
      "deliver; and “Charges” means the amounts payable by the Customer "
      "under clause 5."),
("c", "1.2", "Where a Call-Off conflicts with this Agreement, this Agreement "
      "prevails, save that a Call-Off may vary the Charges, the delivery dates and "
      "the description of the services, and any such variation takes effect for "
      "that Call-Off only."),
("c", "1.3", "References to a clause are to a clause of this Agreement. Headings "
      "are for convenience and do not affect interpretation."),

("h", "2. COMMENCEMENT AND DURATION"),
("c", "2.1", "This Agreement takes effect on 15 January 2026 and, unless "
      "terminated earlier in accordance with clause 11, expires on 14 January 2029."),
("c", "2.2", "Expiry of this Agreement does not of itself terminate a Call-Off "
      "which is then in force. Any such Call-Off continues on the terms of this "
      "Agreement until it is itself completed or terminated."),
("c", "2.3", "The Parties may extend the term by written agreement executed before "
      "the expiry date. No extension is effective if made after that date."),

("pb",),
("h", "3. SUPPLY OF SERVICES"),
("c", "3.1", "The Supplier shall perform the analytics services described in each "
      "Call-Off with reasonable skill and care and in accordance with the standards "
      "of a competent provider of comparable services. The Supplier shall assign "
      "personnel of appropriate seniority to each engagement and shall not "
      "substitute a named lead analyst without the Customer's prior written consent, "
      "which shall not be unreasonably withheld."),
("c", "3.2", "The Supplier shall use only anonymised or pseudonymised operational "
      "data in the production of Deliverables, except where a Call-Off expressly "
      "provides otherwise and the Customer has confirmed in writing that the "
      "necessary legal basis exists."),
("c", "3.3", "Time is not of the essence in respect of any delivery date unless a "
      "Call-Off states that it is."),

("h", "4. REPORTING"),
("c", "4.1", "The Supplier shall deliver to the Customer, by the tenth business day "
      "of each calendar month, a written report covering the preceding month and "
      "setting out the work performed, the effort consumed against each active "
      "Call-Off, the status of each Deliverable and any matter which the Supplier "
      "reasonably considers may put a delivery date at risk."),
("c", "4.2", "The obligation in clause 4.1 applies in every month in which a "
      "Call-Off is in force, whether or not work was performed in that month."),
("c", "4.3", "The Customer shall provide the Supplier with reasonable access to the "
      "operational data, systems and personnel that the Supplier requires in order "
      "to perform the services, and shall respond to a written request for such "
      "access within five business days."),

("h", "5. CHARGES AND PAYMENT"),
("c", "5.1", "The Customer shall pay the Charges set out in each Call-Off. All "
      "amounts stated in this Agreement and in any Call-Off are exclusive of value "
      "added tax, which shall be added at the rate applicable at the tax point."),
("c", "5.2", "The aggregate Charges payable by the Customer under all Call-Offs "
      "made under this Agreement shall not exceed EUR 750,000 over the term. The "
      "Supplier shall notify the Customer in writing once eighty per cent of that "
      "amount has been invoiced, and shall not accept a further Call-Off which "
      "would cause the ceiling to be exceeded."),
("c", "5.3", "The Supplier shall invoice monthly in arrears. The Customer shall pay "
      "each correctly rendered invoice within thirty (30) days of the date of that "
      "invoice, by transfer to the bank account notified by the Supplier in writing."),
("c", "5.4", "If the Customer disputes an invoice in good faith it shall pay the "
      "undisputed portion by the due date and shall notify the Supplier of the "
      "grounds of dispute within fifteen days of receipt. Interest does not accrue "
      "on a disputed amount while the dispute is being resolved in accordance with "
      "clause 12."),

("pb",),
("h", "6. CONFIDENTIALITY"),
("c", "6.1", "The Supplier shall keep confidential all information disclosed to it "
      "by the Customer which is identified as confidential or which a reasonable "
      "person would regard as confidential in the circumstances of its disclosure, "
      "and shall not disclose that information to any third party without the "
      "Customer's prior written consent."),
("c", "6.2", "The obligation in clause 6.1 does not extend to information which is "
      "or becomes public otherwise than through a breach of this Agreement, which "
      "the Supplier already held free of any duty of confidence, or which the "
      "Supplier is required to disclose by law or by a competent regulator, "
      "provided that where disclosure is so required the Supplier gives the "
      "Customer such notice as is lawful and practicable."),
("c", "6.3", "The Supplier may disclose confidential information to those of its "
      "employees and subcontractors who need it in order to perform the services, "
      "provided that the Supplier procures that each such person is bound by "
      "obligations no less onerous than those in this clause 6, and the Supplier "
      "remains liable for any act or omission of that person."),
("c", "6.4", "This clause 6 survives expiry or termination of this Agreement for a "
      "period of five years."),

("h", "7. INTELLECTUAL PROPERTY"),
("c", "7.1", "Each Party retains ownership of the intellectual property rights it "
      "held before the date of this Agreement and of any rights it creates "
      "independently of it."),
("c", "7.2", "On payment in full for a Deliverable, the Supplier assigns to the "
      "Customer all rights in that Deliverable, other than in any pre-existing "
      "component or generic method, in respect of which the Supplier grants the "
      "Customer a perpetual, non-exclusive, royalty-free licence to use it as "
      "incorporated in the Deliverable."),
("c", "7.3", "The Supplier may use the general knowledge, skills and experience "
      "acquired in performing the services, provided it discloses no confidential "
      "information of the Customer in doing so."),

("h", "8. WARRANTIES"),
("c", "8.1", "Each Party warrants that it has the power to enter into this "
      "Agreement and that the person executing it on its behalf is duly authorised "
      "to do so."),
("c", "8.2", "The Supplier warrants that the Deliverables will conform in all "
      "material respects to the description in the relevant Call-Off for a period "
      "of ninety days after acceptance, and that it will remedy any material "
      "non-conformity notified within that period at its own cost."),
("c", "8.3", "Save as expressly stated, all warranties, conditions and terms "
      "implied by statute or common law are excluded to the fullest extent "
      "permitted by law."),

("pb",),
("h", "9. LIABILITY"),
("c", "9.1", "Neither Party excludes or limits its liability for death or personal "
      "injury caused by its negligence, for fraud or fraudulent misrepresentation, "
      "or for any other liability which cannot lawfully be limited."),
("c", "9.2", "Subject to clause 9.1, the total liability of each Party under this "
      "Agreement and all Call-Offs, whether in contract, tort or otherwise, is "
      "limited in aggregate to the Charges paid and payable in the twelve months "
      "preceding the event giving rise to the claim."),
("c", "9.3", "Subject to clause 9.1, neither Party is liable for loss of profit, "
      "loss of anticipated savings, loss of business opportunity or any indirect or "
      "consequential loss."),

("h", "10. DATA PROTECTION"),
("c", "10.1", "Where the Supplier processes personal data on behalf of the Customer "
      "in the course of performing the services, it does so as processor and the "
      "Customer acts as controller. The Parties shall execute a separate data "
      "processing agreement before any such processing begins."),
("c", "10.2", "The Supplier shall not transfer personal data outside the European "
      "Economic Area without the Customer's prior written consent and the "
      "implementation of an appropriate transfer mechanism."),

("h", "11. TERMINATION"),
("c", "11.1", "Either Party may terminate this Agreement on ninety days' written "
      "notice to the other, provided that termination does not affect any Call-Off "
      "then in force, which continues until completed or terminated in accordance "
      "with its own terms."),
("c", "11.2", "Either Party may terminate this Agreement or any Call-Off "
      "immediately by written notice if the other commits a material breach which "
      "is incapable of remedy, or which it fails to remedy within thirty days of "
      "written notice requiring it to do so, or if the other becomes insolvent or "
      "an order is made for its winding up."),
("c", "11.3", "On termination the Customer shall pay for services properly "
      "performed up to the effective date of termination, and the Supplier shall "
      "deliver up all Deliverables in the state they have then reached together "
      "with all confidential information of the Customer in its possession."),

("h", "12. DISPUTES AND GOVERNING LAW"),
("c", "12.1", "The Parties shall attempt in good faith to resolve any dispute by "
      "negotiation between representatives having authority to settle it, "
      "escalating the matter to a member of the senior management of each Party if "
      "it is not resolved within twenty business days."),
("c", "12.2", "This Agreement and any non-contractual obligation arising out of it "
      "are governed by German law, and the Parties submit to the exclusive "
      "jurisdiction of the courts of Hamburg."),

("h", "13. GENERAL"),
("c", "13.1", "This Agreement, together with the Call-Offs made under it, "
      "constitutes the entire agreement between the Parties in relation to its "
      "subject matter and supersedes all prior negotiations and understandings."),
("c", "13.2", "No variation of this Agreement is effective unless it is in writing "
      "and signed by an authorised representative of each Party."),
("c", "13.3", "Neither Party may assign or otherwise transfer its rights under this "
      "Agreement without the prior written consent of the other, save that either "
      "may assign to a group company on written notice."),
("c", "13.4", "A person who is not a Party has no right to enforce any term of this "
      "Agreement."),

("pb",),
("h", "EXECUTION"),
("p", "This Agreement has been executed in two counterparts, each of which is an "
      "original and both of which together constitute one instrument."),
("sig", [
    {"party": "For and on behalf of Northwind Logistics Group GmbH",
     "name": "Katrin Vogel", "capacity": "Managing Director",
     "place": "Hamburg", "date": "15 January 2026"},
    {"party": "For and on behalf of Brightpath Analytics Ltd.",
     "name": "Dr. Elena Marsh", "capacity": "Chief Executive Officer",
     "place": "Dublin", "date": "15 January 2026"},
]),
]},

# =========================================================================== #
#  2  Call-Off — parties by name and address, no registration numbers
# =========================================================================== #
{
"filename": "02_calloff_route_optimisation.pdf",
"title": "CALL-OFF ORDER",
"reference": "Ref. NW-CO-2026-0148-03",
"blocks": [
("p", "This Call-Off Order, reference NW-CO-2026-0148-03, is entered into on "
      "2 March 2026 under and subject to the Master Services Agreement bearing "
      "reference NW-MSA-2026-0148 (the “Framework Agreement”). Terms "
      "defined in the Framework Agreement have the same meaning here."),
("h", "PARTIES"),
("p", "(1) Northwind Logistics Group GmbH, of Speicherstadt 14, 20457 Hamburg, "
      "Germany (the “Customer”); and"),
("p", "(2) Brightpath Analytics Ltd., of 12 Harcourt Street, Dublin 2, Ireland "
      "(the “Supplier”)."),

("h", "1. SCOPE OF WORK"),
("c", "1.1", "The Supplier shall design, calibrate and deliver a route optimisation "
      "model for the Customer's northern European distribution network, covering "
      "the Hamburg, Bremen and Rotterdam hubs and the trunk routes between them."),
("c", "1.2", "The work comprises four workstreams: consolidation and quality "
      "assessment of two years of historical consignment data; construction of a "
      "cost and duration model for each trunk route; development of an optimisation "
      "engine producing daily route plans under stated capacity constraints; and a "
      "validation exercise comparing the engine's plans against three months of "
      "recorded outcomes."),
("c", "1.3", "The Supplier shall deliver the calibrated optimisation model, its "
      "source code, the validation report and a written handover note to the "
      "Customer no later than 30 June 2026."),
("c", "1.4", "The Supplier shall additionally deliver an interim findings note at "
      "the end of the second workstream, which the Parties expect to fall in the "
      "second half of April 2026. The interim note is not a Deliverable for the "
      "purposes of clause 8.2 of the Framework Agreement."),

("pb",),
("h", "2. CUSTOMER RESPONSIBILITIES"),
("c", "2.1", "The Customer shall grant the Supplier read access to its transport "
      "management system for the duration of this Call-Off and shall nominate a "
      "single point of contact within its operations function."),
("c", "2.2", "The Customer acknowledges that a delay by it in providing access or "
      "in responding to a written request for a decision may move the delivery date "
      "in clause 1.3 by a corresponding period, provided the Supplier notifies the "
      "Customer of the delay and its expected effect within five business days of "
      "becoming aware of it."),

("h", "3. CHARGES"),
("c", "3.1", "The Customer shall pay the Supplier a fixed fee of EUR 96,000 for the "
      "work described in clause 1, exclusive of value added tax."),
("c", "3.2", "The fee is payable in three instalments: thirty per cent on execution "
      "of this Call-Off, thirty per cent on delivery of the interim findings note, "
      "and the balance on acceptance of the Deliverables under clause 4. The "
      "Customer shall pay each invoice within thirty (30) days of the date of the "
      "invoice."),
("c", "3.3", "No expenses are recoverable under this Call-Off other than travel "
      "authorised in advance in writing by the Customer."),

("h", "4. ACCEPTANCE"),
("c", "4.1", "The Customer shall have twenty business days from delivery in which "
      "to test the Deliverables against the description in clause 1 and to notify "
      "the Supplier in writing either of acceptance or of any material "
      "non-conformity."),
("c", "4.2", "If the Customer gives no notice within that period the Deliverables "
      "are deemed accepted. Where the Customer notifies a material non-conformity "
      "the Supplier shall remedy it within fifteen business days and the acceptance "
      "period runs afresh in respect of the remedied Deliverable."),
("c", "4.3", "Acceptance is recorded in a certificate of acceptance signed by an "
      "authorised representative of each Party."),

("pb",),
("h", "5. TERM"),
("c", "5.1", "This Call-Off takes effect on 2 March 2026 and expires on "
      "31 August 2026 unless completed or terminated earlier."),
("c", "5.2", "Expiry of this Call-Off does not release either Party from an "
      "obligation which accrued before expiry, including the obligation to pay for "
      "work properly performed."),

("h", "6. OTHER TERMS"),
("c", "6.1", "Save as varied by this Call-Off, the terms of the Framework Agreement "
      "apply in full, including the confidentiality obligations in clause 6 and the "
      "limitations of liability in clause 9 of that agreement."),
("c", "6.2", "The ceiling on aggregate Charges in clause 5.2 of the Framework "
      "Agreement applies to the fee under this Call-Off, and the Parties record "
      "that the fee falls within the remaining headroom."),

("h", "EXECUTION"),
("sig", [
    {"party": "For and on behalf of Northwind Logistics Group GmbH",
     "name": "Tomas Berg", "capacity": "Head of Operations",
     "place": "Hamburg", "date": "2 March 2026"},
    {"party": "For and on behalf of Brightpath Analytics Ltd.",
     "name": "Aoife Nolan", "capacity": "Delivery Director",
     "place": "Dublin", "date": "2 March 2026"},
]),
]},

# =========================================================================== #
#  3  Amendment — recites registration numbers, so identity is settled globally
# =========================================================================== #
{
"filename": "03_amendment_02_to_msa.pdf",
"title": "AMENDMENT No. 2",
"reference": "Ref. NW-MSA-2026-0148-A02",
"blocks": [
("p", "This Amendment No. 2, reference NW-MSA-2026-0148-A02, is made on "
      "26 June 2026 and amends the Master Services Agreement bearing reference "
      "NW-MSA-2026-0148 dated 15 January 2026 (the “Principal Agreement”)."),
("h", "BETWEEN"),
("p", f"(1) {NORTHWIND_FULL} (the “Customer”); and"),
("p", f"(2) {BRIGHTPATH_FULL} (the “Supplier”)."),
("h", "BACKGROUND"),
("p", "The Parties have made three Call-Offs under the Principal Agreement and "
      "anticipate a further programme of work in 2027 and 2028 which cannot be "
      "accommodated within the existing ceiling on Charges or within the existing "
      "term. They therefore wish to amend the Principal Agreement as set out below."),

("h", "1. AMENDMENTS"),
("c", "1.1", "Clause 5.2 of the Principal Agreement is deleted and replaced with "
      "the following: “The aggregate Charges payable by the Customer under all "
      "Call-Offs made under this Agreement shall not exceed EUR 1,100,000 over the "
      "term.”"),
("c", "1.2", "In clause 2.1 of the Principal Agreement the date “14 January "
      "2029” is deleted and replaced with “14 January 2030”."),
("c", "1.3", "A new clause 4.4 is inserted into the Principal Agreement: “The "
      "Supplier shall deliver a consolidated annual review of all work performed "
      "under this Agreement within twenty business days of each anniversary of the "
      "commencement date.”"),

("h", "2. EFFECT"),
("c", "2.1", "This Amendment takes effect on 1 July 2026. The amendments in "
      "clause 1 apply from that date and do not affect any invoice rendered or "
      "Call-Off executed before it."),
("c", "2.2", "Save as amended by this Amendment and by Amendment No. 1 dated "
      "9 April 2026, the Principal Agreement continues in full force and effect, "
      "and references in it to “this Agreement” are to the Principal "
      "Agreement as so amended."),
("c", "2.3", "This Amendment is governed by German law and clause 12 of the "
      "Principal Agreement applies to any dispute arising out of it."),

("h", "EXECUTION"),
("sig", [
    {"party": "For and on behalf of Northwind Logistics Group GmbH",
     "name": "Katrin Vogel", "capacity": "Managing Director",
     "place": "Hamburg", "date": "26 June 2026"},
    {"party": "For and on behalf of Brightpath Analytics Ltd.",
     "name": "Dr. Elena Marsh", "capacity": "Chief Executive Officer",
     "place": "Dublin", "date": "26 June 2026"},
]),
]},

# =========================================================================== #
#  4  NDA — a name-only party, a new party, and the look-alike
#
#  Tri-partite on purpose. The look-alike has to be an actual party: the ontology
#  models parties, and a company mentioned only in the body of a clause has
#  nowhere to go in it, so an agent that correctly follows the ontology would drop
#  it — and a negative control the agent never extracts tests nothing.
# =========================================================================== #
{
"filename": "04_nda_brightpath_corvus.pdf",
"title": "MUTUAL NON-DISCLOSURE AGREEMENT",
"reference": "Ref. BPA-NDA-2026-011",
"blocks": [
("p", "This Mutual Non-Disclosure Agreement, reference BPA-NDA-2026-011, is made "
      "on 14 April 2026 between the parties identified below, each of whom may "
      "disclose information to, and receive information from, each of the others."),
("h", "PARTIES"),
("p", "(1) Brightpath Analytics Ltd. (the \u201cDiscloser\u201d);"),
("p", "(2) Corvus Freight Solutions B.V., a private limited company incorporated in "
      "the Netherlands and registered with the Netherlands Chamber of Commerce under "
      "KvK number 78412903, having its registered office at Weena 690, 3012 CN "
      "Rotterdam, the Netherlands (the \u201cFirst Recipient\u201d); and"),
("p", "(3) Northwind Logistics Solutions Ltd., of 8 Deansgate, Manchester M3 2FW, "
      "United Kingdom (the \u201cSecond Recipient\u201d)."),
("h", "BACKGROUND"),
("p", "The parties intend to prepare a joint response to a tender for a distribution "
      "analytics programme. For that purpose each expects to disclose to the others "
      "information which it regards as confidential, and each is willing to do so "
      "only on the terms set out below. The Second Recipient is a distribution "
      "consultancy under separate ownership from the other parties and from any "
      "customer of them."),
("p", "The obligations in this Agreement are mutual. Each party is a discloser in "
      "respect of the information it provides and a recipient in respect of the "
      "information it receives, and the defined terms above are used only to "
      "identify the parties."),

("h", "1. CONFIDENTIAL INFORMATION"),
("c", "1.1", "\u201cConfidential Information\u201d means any information disclosed "
      "by one party to another in connection with the purpose described above, in "
      "whatever form and whether or not marked as confidential, including "
      "commercial terms, pricing, customer identities, consignment data, methods, "
      "models and the fact and content of the parties\u2019 discussions."),
("c", "1.2", "Confidential Information does not include information which is public "
      "otherwise than through a breach of this Agreement, which the receiving party "
      "lawfully held before disclosure without a duty of confidence, which it "
      "receives from a third party entitled to disclose it, or which it develops "
      "independently without reference to the disclosing party\u2019s information."),

("pb",),
("h", "2. OBLIGATIONS OF THE RECEIVING PARTY"),
("c", "2.1", "Each party shall keep the others\u2019 Confidential Information secret, "
      "shall use it only for the purpose described in the Background, and shall "
      "apply to it at least the degree of care it applies to its own confidential "
      "information of comparable importance, and in no event less than a reasonable "
      "degree of care."),
("c", "2.2", "No party shall disclose another\u2019s Confidential Information to any "
      "person except to those of its officers, employees and professional advisers "
      "who need it for the purpose and who are bound by a duty of confidence, and "
      "except as permitted by clause 3."),
("c", "2.3", "Each party shall notify the others promptly on becoming aware of any "
      "unauthorised disclosure or use of Confidential Information and shall provide "
      "reasonable assistance in limiting its effect."),
("c", "2.4", "No party acquires any right in another\u2019s Confidential Information, "
      "and no licence is granted by implication."),

("h", "3. PERMITTED DISCLOSURE"),
("c", "3.1", "Any party may disclose Confidential Information where required to do "
      "so by law, by a court of competent jurisdiction or by a regulator, provided "
      "that it gives the others such notice as is lawful and practicable and "
      "discloses no more than is required."),
("c", "3.2", "The First Recipient and the Second Recipient may each disclose the "
      "Discloser\u2019s Confidential Information to the other for the purpose of "
      "preparing the joint response, and the Discloser consents to that disclosure."),
("c", "3.3", "No party may disclose Confidential Information to any company in its "
      "own group without the prior written consent of the party which disclosed it."),

("pb",),
("h", "4. RETURN AND DESTRUCTION"),
("c", "4.1", "On written demand, and in any event within thirty days of the "
      "termination of the discussions, each party shall return or destroy the "
      "others\u2019 Confidential Information and shall confirm in writing that it has "
      "done so."),
("c", "4.2", "Clause 4.1 does not require the deletion of a copy retained in a "
      "routine electronic backup, or of a copy which a party is required by law or "
      "by professional rules to retain, provided that any such copy remains subject "
      "to this Agreement for as long as it is retained."),

("h", "5. DURATION"),
("c", "5.1", "This Agreement takes effect on 14 April 2026 and the obligations in "
      "clause 2 continue until 13 April 2031, whether or not the discussions "
      "between the parties continue."),
("c", "5.2", "Any party may withdraw from the discussions at any time on written "
      "notice to the others, which does not affect the obligations in clause 2."),

("h", "6. NO REPRESENTATION AND NO OBLIGATION TO CONTRACT"),
("c", "6.1", "No party makes any representation or warranty as to the accuracy or "
      "completeness of the Confidential Information it discloses, and none is "
      "liable to another for any reliance placed on it."),
("c", "6.2", "This Agreement does not oblige any party to disclose any particular "
      "information, to continue the discussions or to enter into any further "
      "agreement."),

("h", "7. GENERAL"),
("c", "7.1", "This Agreement is governed by Irish law and the parties submit to the "
      "exclusive jurisdiction of the courts of Ireland."),
("c", "7.2", "No variation of this Agreement is effective unless in writing and "
      "signed by an authorised representative of each party."),
("c", "7.3", "The parties acknowledge that damages may not be an adequate remedy for "
      "a breach of clause 2 and that any party may seek injunctive relief."),

("pb",),
("h", "EXECUTION"),
("sig", [
    {"party": "For and on behalf of Brightpath Analytics Ltd.",
     "name": "Dr. Elena Marsh", "capacity": "Chief Executive Officer",
     "place": "Dublin", "date": "14 April 2026"},
    {"party": "For and on behalf of Corvus Freight Solutions B.V.",
     "name": "Pieter de Vries", "capacity": "Managing Director",
     "place": "Rotterdam", "date": "14 April 2026"},
    {"party": "For and on behalf of Northwind Logistics Solutions Ltd.",
     "name": "Rachel Okonkwo", "capacity": "Director",
     "place": "Manchester", "date": "14 April 2026"},
]),
]},

# =========================================================================== #
#  5  Certificate of acceptance — short, and the parties go by short name
# =========================================================================== #
{
"filename": "05_acceptance_certificate.pdf",
"title": "CERTIFICATE OF ACCEPTANCE",
"reference": "Ref. NW-AC-2026-0148-03-01",
"blocks": [
("p", "This Certificate of Acceptance, reference NW-AC-2026-0148-03-01, is issued "
      "on 7 July 2026 under clause 4.3 of the Call-Off Order bearing reference "
      "NW-CO-2026-0148-03."),
("h", "PARTIES"),
("p", "(1) Northwind Logistics Group GmbH, of Speicherstadt 14, 20457 Hamburg, "
      "Germany (“Northwind”); and"),
("p", "(2) Brightpath Analytics Ltd., of 12 Harcourt Street, Dublin 2, Ireland "
      "(“Brightpath”)."),

("h", "1. ACCEPTANCE"),
("c", "1.1", "Northwind confirms that the Deliverables under the Call-Off, being "
      "the calibrated route optimisation model, its source code, the validation "
      "report and the written handover note, were delivered on 26 June 2026 and "
      "were tested during the acceptance period."),
("c", "1.2", "Northwind accepts the Deliverables. Two observations recorded during "
      "testing, concerning the treatment of partial loads on the Bremen–"
      "Rotterdam trunk route and the labelling of one output column, were resolved "
      "by Brightpath before the date of this Certificate and are not material "
      "non-conformities."),
("c", "1.3", "The ninety day warranty period under clause 8.2 of the Framework "
      "Agreement runs from the date of this Certificate."),

("h", "2. FINAL PAYMENT"),
("c", "2.1", "The balance of the fixed fee, being EUR 28,800 exclusive of value "
      "added tax, becomes payable on the issue of this Certificate. Brightpath "
      "shall invoice that amount and Northwind shall pay it within thirty (30) days "
      "of the date of the invoice."),
("c", "2.2", "Nothing in this Certificate discharges Brightpath from its "
      "obligations under clause 6 of the Framework Agreement, which continue "
      "according to their terms."),

("h", "EXECUTION"),
("sig", [
    {"party": "For and on behalf of Northwind Logistics Group GmbH",
     "name": "Tomas Berg", "capacity": "Head of Operations",
     "place": "Hamburg", "date": "7 July 2026"},
    {"party": "For and on behalf of Brightpath Analytics Ltd.",
     "name": "Aoife Nolan", "capacity": "Delivery Director",
     "place": "Dublin", "date": "7 July 2026"},
]),
]},
]
