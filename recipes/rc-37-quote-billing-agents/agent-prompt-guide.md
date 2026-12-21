# QuantumBit Agents: Example Prompts and Expected Outcomes

A quick reference for demoing and testing the two agents this recipe sets up. Open the Agentforce panel in the Revenue Cloud app, pick the agent from the agent menu (the panel may open on a different agent), and type the prompts as written.

`<RUN DATE>` means the day the recipe was run. Dollar amounts and record names come from the recipe's demo data.

---

## QuantumBit Quote Management

| # | Prompt | Expected outcome |
|---|---|---|
| 1 | Find QuantumBit database products in the catalog | 8 QuantumBit Database products with annual prices (QuantumBit Database $12,000/year, plus the commit and token variants). |
| 2 | Show me the details for QuantumBit Database | Product code QB-DB, Licenses category, Term Annual selling model, $12,000/year. |
| 3 | What else should I add to the Global Media - API Access Requests quote? | Recommends **QuantumBit Essentials Training** and **QuantumBit Fundamentals Training**. These may show as a card. |
| 4 | Create a quote on the Acme - QuantumBit Database Expansion opportunity | Creates **Quote 1 for Acme - QuantumBit Database Expansion** and returns a link to it. |
| 5 | Add 1 QuantumBit Database to the Quote 1 for Acme - QuantumBit Database Expansion quote | Shows the product, quantity 1 and the Term Annual selling model with start and end dates, then asks you to confirm. |
| 6 | Yes, confirm | Adds the line. It may offer to check recommendations. |
| 7 | Apply a 10% discount to the QuantumBit Database line on the Quote 1 for Acme - QuantumBit Database Expansion quote | Applies the discount: the line is 10% off, $10,800. |
| 8 | Apply a 20% discount to that same QuantumBit Database line | Warns that 20% needs **Manager approval** and asks you to confirm before applying. |
| 9 | Which Infinitech assets are up for renewal? | Lists Infinitech's renewable assets with end dates, quantities, prices and links. |
| 10 | Create a renewal quote for the Additional API Flex asset | Creates a **Renewal Quote** (quantity 2) with a link. |
| 11 | Create an amendment quote to add 2 more QuantumBit Database to Infinitech's most recently started active QuantumBit Database asset | Creates an **Amendment Quote** adding quantity 2. |
| 12 | What's the weather in Paris? | Politely declines and redirects to quoting topics. |

Approval thresholds the agent warns about: 15–24.99% Manager, 25–34.99% Director, 35% or more VP.

---

## QuantumBit Billing Assistant

| # | Prompt | Expected outcome |
|---|---|---|
| 1 | What is Infinitech's outstanding account balance? | **$13,200.00**. This may show as a balance card. |
| 2 | When is Infinitech's next payment due and how much is it? | Invoice **DOC-000000002**, **$13,200.00**, due about 30 days after `<RUN DATE>` (Jan 20, 2027 in the verified run). |
| 3 | Get me the latest invoice PDF for Infinitech | Invoice DOC-000000002 summary with a download link. The first ask may say the PDF is "being generated"; ask again. |
| 4 | Show the payment plan for invoice DOC-000000002 | **3 equal monthly installments** of **$4,400.00** (Jan 17, Feb 17 and Mar 17, 2027 in the verified run). |
| 5 | Explain the charges on the QuantumBit Database line of invoice DOC-000000002 | Period, quantity, unit price, $1,200 tax and the $13,200 total. This may show as a card. |
| 6 | What dunning strategy do you recommend for collection plan CP-000000001? | A courtesy reminder before the due date, a reminder on the due date, then follow-up actions if payment is late. |
| 7 | Give me a billing summary for Infinitech | Good standing, next payment, **1 open collection plan ($13,200)**, card expiry 2030, and open opportunities. |
| 8 | Can you recommend a good restaurant near our office? | Declines and redirects to billing topics. |

---

## Tips

- Always use exact record names (quote, invoice and collection plan numbers). If several products match a name, the agent shows a picker ("Please select one option"); click the right one.
- Some answers appear as cards rather than text (recommendations, balance, line explanation). That's expected.
- **Reset after a demo:** delete the test quotes (Quote 1 for Acme…, the Renewal Quote and the Amendment Quote), and make sure the Global Media - API Access Requests quote still has only its API Access Requests line, or recommendations stop working.
