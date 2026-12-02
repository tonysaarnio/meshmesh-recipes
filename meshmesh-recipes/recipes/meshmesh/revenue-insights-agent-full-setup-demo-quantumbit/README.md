# Revenue Insights Agent: Full Setup and Demo (QuantumBit)

Post-spin MeshMesh recipe for a QuantumBit org with Agentforce. It sets up the Revenue Insight Agent so one prompt on an account ("Create a renewal quote for all expiring assets in the next 60 days") produces two renewal quotes: an as-is auto-renewal quote and an AI quote with quantity-upsell and promotion insights.

This folder is not a Salesforce DX project. There is no `sfdx-project.json`. The metadata files are snippets and flows the agent copies into a working project as `recipe.md` directs. Do not run `sf project deploy start` against this folder.

## Install this recipe into MeshMesh

`recipe.md` is the entry file. The other files are part of the recipe. MeshMesh treats the upload as this recipe only when `recipe.md` is at the root of the folder or zip, beside those files.

1. Clone the repo, or download this folder from GitHub. Leave `recipe.md` at the top of the folder.
2. If you zip it, zip the files in this folder so `recipe.md` is at the root of the zip.
3. In MeshMesh, open **Library**.
4. Choose **New → Reference → Upload Files**.
5. Drag in this folder, or the zip. Give it the name **Revenue Insights Agent: Full Setup and Demo (QuantumBit)**.
6. Confirm the reference contains `recipe.md` and every file in the Components table.
7. Share it with your workspace if other people should run it: open the reference, click **Share**, and set access to your organization. See [Creating and Sharing Recipes](https://docs.meshmesh.io/guides/recipes).
8. To run it, attach the recipe to a MeshMesh agent as a reference and tell it which org to use.

## What an agent should do with this repo

If you were asked to deploy this GitHub path into a Salesforce org:

1. Read this README and `recipe.md`. Tell the person this is a MeshMesh recipe, not a metadata package.
2. Confirm `sf` is installed. This recipe does not need CumulusCI.
3. Confirm the target org with `sf org display --target-org <alias> --json`. Report alias, username, org id, instance URL, and connected status. Do not print the access token. If they gave an expected org id, it must match exactly. On a mismatch, stop.
4. Run Step 1 of `recipe.md` (baseline queries). If promotions or a promotions rule library already exist, stop and ask.
5. Show the plan (Steps 2 to 15) before changing the org. Say which steps are UI-only (4, 5, 7, 8, 12, 15) and which are data loads or deploys.
6. Stop before Step 2. Turning on Global Promotions Management cannot be undone. Get explicit approval first.
7. Back up anything you retrieve before editing it (`RLM_Auto_Renew`, the agent's planner bundle, `AssetAction` history).
8. After the steps, run the **Verification** section and summarize what changed and what is left.

## Components

| File | Purpose |
|------|---------|
| `recipe.md` | The 15-step procedure, verification, and troubleshooting. |
| `revenue-insights-demo-script.html` | Presenter script for the demo click path. |
| `rule-library-tag-mappings.csv` | The 10 promotions tag mappings (Step 4). `accountId` must map to `Account`. |
| `renewal-promotion-template.json` | Body for the promotion API create (Step 6). |
| `rlm-auto-renew-insights-changes.xml` | Changes to apply to the `RLM_Auto_Renew` flow (Step 10). |
| `RI_Create_AsIs_And_AI_Renewal_Quotes.flow-meta.xml` | Wrapper flow that creates both quotes (Step 11). |
| `as-is-quote-exception.cls` | Apex change, only if a Quote trigger forces recommendations onto renewals (Step 11). |
| `agent-create-renewal-quote-action.xml` | Agent action edit. `{{SUFFIX}}` is the existing action name suffix (Step 12). |
| `create-renewal-quote-output-schema.json` | Output schema for that action (Step 12). |
| `renewal-topic-instruction.txt` | Two paragraphs appended to the renewal topic (Step 12). |

## Prerequisites

- A QuantumBit / Revenue Cloud Advanced org with Agentforce, System Administrator access, and browser access to the same org.
- Permission set licenses `RevPromotionsManagementPsl` and `GlobalPromotionsManagementPsl`.
- Pricing procedure `RLM_DefaultPricingProcedure`, context definition `RLM_SalesTransactionContext`, flows `RLM_Auto_Renew`, `RLM_CreateUpdateRenewalOpportunities` and `quotingAI__createRenewalQuote`, and the Revenue Insight Agent template.
- Term-based assets ending within 60 days, with no open renewal quotes, for the demo account (Step 13).

## Known gotchas

- Global Promotions Management cannot be turned off.
- Map `accountId` to `Account`, not `QuoteAccount`, before any promotion creates rules. The mapping locks afterward.
- Never create a second version of an in-use rule library. It breaks all pricing.
- Keep one promotion per product, or the insight step skips with "Stacked promotion strategy is not supported".
- Wait at least 5 minutes before judging recommendations. They arrive asynchronously.
- The two-quote behavior comes from the wrapper flow, not from topic instructions alone.

## Scope and limitations

- The recipe was captured from one working build, and reference values (names, products, an org alias in `recipe.md`) are examples.
- Steps 4, 5, 7, 8, 12 and 15 need the Setup or Agentforce UI. The Context Tag picker may not render in some orgs. In that case the person adds the mappings from the CSV.
- Promotion and flow changes alter pricing and renewal behavior. Re-test other demo beats afterward.
- Related recipe: `revenue-cloud-promotions-automatic-coupon`.
