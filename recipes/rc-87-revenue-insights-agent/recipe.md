# RC-87 Analytics · Revenue Insights Agent: Full Setup and Demo (QuantumBit)

## Overview
Sets up the Revenue Insight Agent end to end on a fresh QuantumBit (Revenue Cloud) demo org, so that one agent prompt on an account, "Create a renewal quote for all expiring assets in the next 60 days", produces **two** renewal quotes: an **as-is auto-renewal quote** and an **AI-generated quote** carrying two insight types: a **quantity upsell** (weighted-average growth of past upsell/downsell asset actions) and an **applicable promotion**. It also configures promotions so they work for both new sales and renewals, makes the nightly auto-renew automation produce insight quotes attached to the Renewal Forecast Opportunity, and prepares demo data.

Captured from a working build on `vandeep-rev-insights-mvowdr` (Dec 2026). Values in `<ANGLE_BRACKETS>` are placeholders; reference-org values are given as examples.

**Order matters:** promotions (steps 2–6) → Revenue Insights + agent (7–9) → renewal automation (10) → two-quote action (11–12) → demo data (13–14) → click-path test (15).

## Prerequisites

### Required Connections
- Salesforce org (salesforce-core) with System Administrator access: a QuantumBit / Revenue Cloud Advanced demo org with Agentforce. Use the org alias **literally** in every command, never via a shell variable.
- Browser access to the same org (open via openSalesforceOrg). Steps 4, 5, 7, 8, 12 and 15 are UI-only.

### Other Requirements
- Licences: Revenue Cloud Advanced, Agentforce, `RevPromotionsManagementPsl` and `GlobalPromotionsManagementPsl` permission set licences.
- Org has: pricing procedure `RLM_DefaultPricingProcedure`, context definition `RLM_SalesTransactionContext`, scheduled flow `RLM_Auto_Renew`, flow `RLM_CreateUpdateRenewalOpportunities`, managed flow `quotingAI__createRenewalQuote`, and the Revenue Insight Agent template (`revcloud_insight_agent__RevenueInsightAgent`).
- Supporting files in this recipe: `rule-library-tag-mappings.csv`, `renewal-promotion-template.json`, `rlm-auto-renew-insights-changes.xml`, `RI_Create_AsIs_And_AI_Renewal_Quotes.flow-meta.xml`, `agent-create-renewal-quote-action.xml`, `create-renewal-quote-output-schema.json`, `renewal-topic-instruction.txt`, `as-is-quote-exception.cls`.
- Use the salesforce-browser instructions before any browser navigation, and the metadata instructions for retrieve/deploy.
- Production orgs: Apex deploys need tests (`--test-level RunSpecifiedTests`).

## Steps

### Step 1: Baseline the org
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT Id, Name, ApiName, UsageType FROM RuleLibrary"
sf data query --target-org <ORG_ALIAS> -q "SELECT ApiName, VersionNumber, IsActive, Rank FROM ExpressionSetVersion WHERE ApiName LIKE 'RLM_DefaultPricingProcedure%'"
sf data query --target-org <ORG_ALIAS> -q "SELECT Name, IsActive FROM Promotion"
sf data query --target-org <ORG_ALIAS> -q "SELECT Id, DeveloperName, AgentTemplate FROM BotDefinition WHERE AgentTemplate LIKE '%Insight%'"
sf data query --target-org <ORG_ALIAS> --use-tooling-api -q "SELECT Name, Status FROM ApexTrigger WHERE TableEnumOrId = 'Quote'"
```
If promotions or a promotions rule library already exist, **stop and ask the user** before changing them. Never create a second version of an in-use rule library (see Troubleshooting).

### Step 2: Turn on Global Promotions Management (UI, irreversible)
Get explicit user approval. Setup → `/lightning/setup/UnifiedPromotionsSetupNode/home` → turn on **Global Promotions Management** (OK), confirm **Promotion Evaluation and Execution** is on, turn on **Product Catalog Management** (OK). Then assign the user `PromotionDesigner` and `PromotionViewer` permission sets plus both promotion PSLs if missing.

### Step 3: Create the promotions rule library
```bash
sf data create record --target-org <ORG_ALIAS> --sobject RuleLibrary --values "Name='Revenue Promotions' ApiName=Revenue_Promotions UsageType=GlobalPromotionsForRLM ContextDefinitionName=RLM_SalesTransactionContext"
sf data query --target-org <ORG_ALIAS> -q "SELECT Id, ApiName, Status FROM RuleLibraryVersion WHERE RuleLibrary.ApiName='Revenue_Promotions'"
```
A Draft `Revenue_Promotions_V1` is created automatically.

### Step 4: Add the 10 tag mappings, then activate (UI)
Open the version record → **Custom Tag Mapping** → **New** (Save & New) for every row in `rule-library-tag-mappings.csv`. **accountId must map to `Account`, not `QuoteAccount`.**
- The Context Tag picker can fail to render options in some sessions/orgs. If it shows nothing, ask the user to add the mappings manually from the CSV.
- Verify before activating. Open the version page and read the `aura.ContextRules.getContextTagMappings` network response (browser `requests` / `response-body`). It must list exactly the 10 pairs.
- Activate: version page → Show more actions → **Activate** → **Continue**. Mappings lock once promotions create rules.

### Step 5: Add Promotion Execution to a NEW pricing procedure version (builder UI)
Keep the current active version live until the new one is proven.
1. Open the builder: `/builder_industries_interaction_rule/ruleBuilder.app?ruleId=<ACTIVE_EXPRESSIONSETVERSION_ID>`.
2. **Save As → New Pricing Procedure Version**: name `<VERSION_NAME>`, version number = next number. Save (allow 45 s).
3. Use the top-level **Add** right after the **Apply bundle-based adjustments** group → **List Group**.
4. In its List Operation, set Filter Condition Requirements to All Conditions (AND): Resource `ItemPricingSource` (SalesTransactionItem), Operator **Not Equals**, Value `LastTransaction`.
5. Inside the group, **Add** → **Calculate discounts based on promotion rules**. Set Rule Library by clicking the result row `Revenue_Promotions (GlobalPromotionsForRLM)` until it shows as a pill. Promotion Scope `Line`. Inputs: Subtotal→`ItemNetTotalPrice`, Quantity→`LineItemQuantity`, Input Unit Price→`NetUnitPrice`. Outputs: Net Unit Price→`NetUnitPrice`, Subtotal→`ItemNetTotalPrice` (type the value, then ArrowDown + Enter).
6. **Save** and wait for "Saved!". Do not activate yet.
7. Give it a rank, then swap safely. Activate the new version **first**, confirm success, and only then deactivate the old one:
```bash
sf data update record --target-org <ORG_ALIAS> --sobject ExpressionSetVersion --record-id <NEW_VERSION_ID> --values "Rank=<NEXT_RANK>"
sf data update record --target-org <ORG_ALIAS> --sobject ExpressionSetVersion --record-id <NEW_VERSION_ID> --values "IsActive=true"
# RC-87 Analytics · Revenue Insights Agent: Full Setup and Demo (QuantumBit)
sf data update record --target-org <ORG_ALIAS> --sobject ExpressionSetVersion --record-id <OLD_VERSION_ID> --values "IsActive=false"
```
Rollback = reactivate the old version, then deactivate the new one.

### Step 6: Turn on promotions for transactions and create promotions
1. Revenue Settings (`/lightning/setup/RevenueSettings/home`): turn on **Promotions for Transactions** (click via `eval el => el.click()` if blocked) and pick **Revenue Promotions** in Rule Library. It auto-saves. This only saves while the active pricing procedure contains a Promotion Execution element.
2. Product Discovery promo library:
```xml
<!-- force-app/main/default/settings/ProductDiscovery.settings-meta.xml -->
<ProductDiscoverySettings xmlns="http://soap.sforce.com/2006/04/metadata">
    <promoContextMappingNameOrgValue>ProductDiscoveryPromoMapping</promoContextMappingNameOrgValue>
    <promoRuleLibraryNameOrgValue>Revenue_Promotions</promoRuleLibraryNameOrgValue>
</ProductDiscoverySettings>
```
3. For each promotion, collect every PSM on the product, fill `renewal-promotion-template.json` (one `rewardDetailsList` entry per PSM), POST it, then activate it:
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT ProductSellingModel.Id, ProductSellingModel.Name FROM ProductSellingModelOption WHERE Product2Id='<TARGET_PRODUCT_ID>'"
sf api request rest "/services/data/v68.0/global-promotions-management/promotions" --method POST --body @promo.json --target-org <ORG_ALIAS>
sf data query --target-org <ORG_ALIAS> -q "SELECT Id, IsActive FROM Promotion WHERE Name='<PROMO_NAME>'"
sf data update record --target-org <ORG_ALIAS> --sobject Promotion --record-id <PROMOTION_ID> --values "IsActive=true"
```
- The CLI prints an update warning that can break JSON parsing. **Always re-query by name before retrying a POST**, or you get a duplicate.
- **One promotion per product.** Two promotions matching the same product make the insight step skip with "Stacked promotion strategy is not supported".
- For the coupon pattern, see the separate *revenue-cloud-promotions-automatic-coupon* recipe.

### Step 7: Enable Revenue Insights (UI)
Revenue Settings → turn on **Revenue Insights**. Promotion recommendations need both Revenue Insights and Promotions for Transactions on. Without them the insight shows "Global Promotions Revenue Cloud Integration is not enabled on this org", or the refresh fails with UNKNOWN_EXCEPTION.

### Step 8: Create the Revenue Insight Agent from its template (UI)
Agentforce Studio → **New Agent** → **Revenue Insight Agent** → Select → enter details → Let's Go → Commit Version & Activate. Then grant access:
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT Parent.Name FROM SetupEntityAccess WHERE SetupEntityId='<BOT_DEFINITION_ID>'"
sf org assign permset --name <AGENT_ACCESS_PERMSET> --target-org <ORG_ALIAS>
```
(In the reference org the permission set was `Revenue_Insight_Agent_Access`.) This is a legacy GenAiPlannerBundle agent, not Agent Script. Maintain it on that path.

### Step 9: Sync context definitions
Setup → Context Definitions → Custom Definitions: every definition extended from `SalesTransactionContext__stdctx` must show **Synced**. Click Sync where it doesn't.

### Step 10: Make the nightly renewal produce insight quotes on the forecast opportunity
Retrieve `Flow:RLM_Auto_Renew`, back it up, apply all changes in `rlm-auto-renew-insights-changes.xml`, then deploy. Deploying creates a new active version. The changes are: an Apex-defined `TransactionOptions` variable with `revenueRecommendation=true` passed as `transactionOptions`, `OutputType` = `Quote`, `NoOfDaysInFuture` = `<RENEWAL_WINDOW_DAYS>`, and a lookup that passes the account's open **Renewal Forecast Opportunity** as `renewOpportunityId`.
```bash
sf project retrieve start --target-org <ORG_ALIAS> -m "Flow:RLM_Auto_Renew"
sf project deploy start --target-org <ORG_ALIAS> --source-dir force-app/main/default/flows/RLM_Auto_Renew.flow-meta.xml
```
Verify by invoking the same action the flow uses:
```bash
echo '{"inputs":[{"renewAssetIds":["<ASSET_ID>"],"renewOutputType":"Quote","renewOpportunityId":"<FORECAST_OPP_ID>","transactionOptions":{"revenueRecommendation":true}}]}' > t.json
sf api request rest "/services/data/v68.0/actions/standard/initiateRenewal" --method POST --body @t.json --target-org <ORG_ALIAS>
```
`renewAssetIds` must be a JSON array. Delete the test quote afterwards.

### Step 11: Deploy the two-quote wrapper flow
Deploy `RI_Create_AsIs_And_AI_Renewal_Quotes.flow-meta.xml` (copy it to `force-app/main/default/flows/`). It calls `quotingAI__createRenewalQuote` as two **subflows** (an autolaunched flow can't call a flow as an action, and subflows have no fault connector): first with recommendations **off**, then **on**. It names the quotes "Renewal Quote - As-Is" and "Renewal Quote - AI Insights", and returns `asIsRenewalQuoteId`, `renewalQuoteId` (AI), `isSuccess` and `errorMessage`.
```bash
sf project deploy start --target-org <ORG_ALIAS> --source-dir force-app/main/default/flows/RI_Create_AsIs_And_AI_Renewal_Quotes.flow-meta.xml
```
**If Step 1 found a Quote trigger that force-enables recommendations on renewal quotes**, apply `as-is-quote-exception.cls` to the job it enqueues and deploy with that class's test. Without it the as-is quote turns into a second AI quote 1–4 minutes later:
```bash
sf project deploy start --target-org <ORG_ALIAS> --source-dir force-app/main/default/classes/<QUEUEABLE_CLASS>.cls --test-level RunSpecifiedTests --tests <QUEUEABLE_TEST_CLASS>
```
Test the flow, then wait **at least 5 minutes** before judging, because recommendations arrive asynchronously:
```bash
echo '{"inputs":[{"assetIds":["<ASSET_ID_1>","<ASSET_ID_2>"],"revenueRecommendation":true}]}' > w.json
sf api request rest "/services/data/v68.0/actions/custom/flow/RI_Create_AsIs_And_AI_Renewal_Quotes" --method POST --body @w.json --target-org <ORG_ALIAS>
sf data query --target-org <ORG_ALIAS> -q "SELECT QuoteNumber, Name, TotalPrice, (SELECT Id FROM QuoteRecommendationSummaries) FROM Quote WHERE Id IN ('<AS_IS_ID>','<AI_ID>')"
```
Expected: the As-Is quote keeps current-quantity pricing with no summary; the AI quote has a summary and upsell pricing. Delete both quotes.

### Step 12: Point the agent's Create Renewal Quote action at the wrapper
1. Retrieve and back up the agent's planner bundle:
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT DeveloperName FROM GenAiPlannerDefinition WHERE MasterLabel = 'Revenue Insight Agent'"
sf project retrieve start --target-org <ORG_ALIAS> -m "GenAiPlannerBundle:<PLANNER_BUNDLE_NAME>"
```
2. Edit the CreateRenewalQuote local action as in `agent-create-renewal-quote-action.xml` (new description, `invocationTarget` = `RI_Create_AsIs_And_AI_Renewal_Quotes`). In that file, `{{SUFFIX}}` stands for the suffix on the existing action's `fullName` and `developerName` in the retrieved bundle. Keep the retrieved names and don't paste the placeholder into the org. Then replace its `output/schema.json` with `create-renewal-quote-output-schema.json`.
3. In the same file, in the **Expiring Assets and Renewal** topic's `genAiPluginInstructions` description, append the two paragraphs from `renewal-topic-instruction.txt`. Those paragraphs start "When the user asks to create a renewal quote…" and "Date windows: …". Keep the existing context lines unchanged.
4. Deactivate the agent in Agentforce Builder (`/AiCopilot/copilotStudio.app#/copilot/builder?copilotId=<BOT_DEFINITION_ID>` → Deactivate → OK), deploy, then reactivate (Activate → **Ignore & Activate**):
```bash
sf project deploy start --target-org <ORG_ALIAS> --source-dir force-app/main/default/genAiPlannerBundles/<PLANNER_BUNDLE_NAME>
sf data query --target-org <ORG_ALIAS> -q "SELECT DeveloperName, InvocationTarget FROM GenAiFunctionDefinition WHERE DeveloperName LIKE 'CreateRenewalQuote_%'"
```
`InvocationTarget` must equal the wrapper flow's DurableId (`SELECT DurableId FROM FlowDefinitionView WHERE ApiName='RI_Create_AsIs_And_AI_Renewal_Quotes'`).

### Step 13: Prepare the demo account and assets
Pick (or create via Quote → Order → Activation) an account `<DEMO_ACCOUNT>` with term-based assets whose `LifecycleEndDate` is within 60 days, two completed terms (two AssetStatePeriods), and **no open renewal quotes**:
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT Account.Name, Name, LifecycleEndDate, CurrentQuantity, Id FROM Asset WHERE LifecycleEndDate >= TODAY AND LifecycleEndDate <= NEXT_N_DAYS:60 ORDER BY Account.Name"
```
Avoid evergreen (no end date) and cancelled assets. In the reference org this was Meridian Health Systems: 5 Trellix assets ending 7 Dec 2026.

### Step 14: Give the assets a consistent upsell history and a promotion
The quantity insight reads AssetAction history. The rules that made it work:
- **Initial Sale** dated at the first state period's start, `TotalQuantity` = initial quantity.
- **Upsell/Downsell** actions carry running `TotalQuantity` values in date order. Seeded rows with `TotalQuantity = 0` produce a flat 0% recommendation.
- **The latest-dated action must have an AssetActionSource.** Normally that's the Renewals action created by a real renewal. If an unsourced upsell is the latest, every renewal fails with "Asset Action … doesn't have an associated asset action source". Never move the sourced Renewals action earlier than the seeded upsells.

Prefer real amendments, which create sourced actions. If history was seeded directly, back up first, then fix the totals with this procedure (run as a script the agent creates; Python, run with `-I`):
```text
for each demo asset:
  periods = AssetStatePeriod ordered by StartDate
  actions = AssetAction ordered by ActionDate
  update Initial Sale: ActionDate = periods[0].StartDate, TotalQuantity = its QuantityChange
  running = initial quantity
  for each Upsells/Downsells action in date order: running += QuantityChange; update TotalQuantity = running
  leave the Renewals action (sourced, latest) unchanged
```
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT FIELDS(ALL) FROM AssetAction WHERE Asset.AccountId='<DEMO_ACCOUNT_ID>' LIMIT 200" --json > asset_actions_backup.json
```
Then create **one** automatic promotion (Step 6) on one renewing product, e.g. 10% on `<HERO_PRODUCT>` Term Annual/Term Monthly. In the reference org this was Trellix Endpoint Security (ENS).

### Step 15: Run the demo click path in the UI
1. Delete any open renewal quotes on the demo account.
2. Open `<DEMO_ACCOUNT>` → Agentforce panel → agent menu → **Revenue Insight Agent** (the panel defaults to another agent) → Select.
3. Prompt: `Create a renewal quote for all expiring assets in the next 60 days.`
4. Wait up to 3 minutes. Expect "Renewal quotes created for all N eligible assets…" plus a card for **Renewal Quote - AI Insights**. Confirm both quotes exist:
```bash
sf data query --target-org <ORG_ALIAS> -q "SELECT QuoteNumber, Name, TotalPrice, CreatedDate FROM Quote WHERE AccountId='<DEMO_ACCOUNT_ID>' AND Name LIKE 'Renewal Quote -%' ORDER BY CreatedDate"
```
5. Open the AI quote → Quote Lines → **AI Insights** on `<HERO_PRODUCT>`: promotion Applied, previous vs recommended quantity, and reasoning.
6. Delete both quotes to reset for the next run.

## Verification
- `RuleLibraryVersion` for Revenue_Promotions is **Active** with 10 mappings (accountId → Account).
- Exactly one `RLM_DefaultPricingProcedure` version is active, and it contains one `PromotionExecution` step referencing `Revenue_Promotions` (check via retrieve).
- New sale: adding `<PROMO_PRODUCT>` to a quote creates a QuoteLinePriceAdjustment with AdjustmentSource `Promotion` (reference: $360 → $324).
- Renewal-opportunity calculation succeeds with promotions active:
```bash
echo '{"inputs":[{"orderId":"<TERM_ORDER_ID>"}]}' > o.json
sf api request rest "/services/data/v68.0/actions/standard/getRenewableAssetsSummary" --method POST --body @o.json --target-org <ORG_ALIAS>
```
- AI quote QuoteLineItemRecommendation rows: `QuantityUpdate` Applied with RecommendedQuantity > current on lines with growth, and `Promotion` Applied on the hero product. The as-is quote has no QuoteRecommendationSummary after 5 minutes.
- Agent: the click path in Step 15 creates two correctly named quotes.

## Troubleshooting

### Issue: Renewal Forecast Opportunities stop being created or updated after promotions are added (SF-Pricing-00027 in getRenewableAssetsSummary)
**Cause:** The promotions rule library maps `accountId` to `QuoteAccount`. That tag is only populated from quotes, so order-based renewal calculations fail during promotion evaluation.
**Fix:** Map accountId → **Account** before any promotion creates rules (Step 4). Once rules exist the mapping is locked ("Context Tag Mapping cannot be updated/deleted, since given Rule Library Version has existing rules"). Clearing it requires deleting the promotions (their rules go with them), editing the mapping, then recreating the promotions.

### Issue: Creating a second rule library version breaks ALL pricing (SF-Pricing-00024 "couldn't retrieve the promotion details")
**Cause:** The pricing procedure resolves the library to its latest version. An empty Draft v2 takes over, and v2 can't be deleted while a procedure references the library. Cloning via `CloneSourceRuleLibVerId` returned an internal error (ErrorId 8129031-245329). In the reference org the old library never recovered.
**Fix:** Never create extra versions of an in-use library. Build a **new library** (Step 3) instead. Emergency restore: activate a pricing procedure version without the promotion step. To remove an old library's references, edit the inactive procedure versions to drop the promotion group, delete them, then delete the stray version.

### Issue: Active expression set version can't be edited
**Cause:** "You can't update the expression set version … because it's active." Activating a new version also fails without a rank ("Enter a valid rank").
**Fix:** Save As New Version (Step 5), set `Rank`, activate it first, then deactivate the old version. Ranks must be unique.

### Issue: Revenue Settings rule library won't save ("Add a Promotion Execution element to the default transaction pricing procedure")
**Cause:** The active procedure has no Promotion Execution element.
**Fix:** Activate the promotion-enabled version first, then set the Rule Library.

### Issue: Renewal promotion recommendation is Skipped
**Cause:** One of three things. "Stacked promotion strategy is not supported by this insight step" means two promotions match the product. "Global Promotions Revenue Cloud Integration is not enabled" means Promotions for Transactions or Revenue Insights is off. "No promotion applicable" means no promotion targets that product.
**Fix:** Keep one promotion per product, turn both settings on (Steps 6–7), and create a promotion for the renewing product.

### Issue: Quantity insight is flat ("Recommending X (from X)")
**Cause:** Seeded AssetActions have `TotalQuantity = 0`, are out of date order, or there's under one completed term of history.
**Fix:** Apply Step 14.

### Issue: Agent creates one quote, or two AI quotes
**Cause:** Topic instructions alone don't control it: the template's built-in instructions win, and the agent fills `revenueRecommendation` itself. An org trigger may also force recommendations onto every renewal quote.
**Fix:** Use the wrapper flow (Steps 11–12). Add the as-is exception if such a trigger exists.

### Issue: Agent says "No renewal-eligible assets… on or before 2026-01-30" (wrong year)
**Cause:** The model miscalculates the cutoff year.
**Fix:** The date-window instruction (Step 12) makes it self-correct and offer the right date. In a demo, click the suggestion or say "through <DATE>".

### Issue: Agent finds no eligible assets although the dates are right
**Cause:** An open renewal quote already exists for those assets.
**Fix:** Delete it and ask again.

### Issue: Agent stops and asks to proceed / "missing required input"
**Cause:** Conversation state left over from earlier failed turns.
**Fix:** Clear history in the panel and resend the prompt.

### Issue: Context Tag picker shows no options
**Cause:** A UI defect in some orgs. The dialog never requests tags, and there's no API for these mappings.
**Fix:** Ask the user to enter the mappings from the CSV in their own session, then verify them via the page's getContextTagMappings response.

### Issue: Rule library version can't be deactivated or deleted ("referenced Pricing Procedure: [9QB…]")
**Cause:** A pricing procedure definition version (active or inactive) still has a Promotion Execution step pointing at it.
**Fix:** Look up `ExpressionSetDefinitionVersion` by that ID, remove the promotion group from that (inactive) version, or delete it, then retry.

## Notes
- The agent reply card shows only the AI quote (the action's main output). Show the as-is quote from the account's Quotes list.
- Recommendations arrive 1–4 minutes after quote creation. Always wait before judging results.
- Renewal lines are priced from the last transaction and skip the pricing-procedure promotion step by design. On renewals, the discount surfaces through the AI Insights recommendation.
- Revenue Insight Agent topics: summary, line-level explanation (prompt template), product list, refresh, and expiring assets/renewal. The upsell calculation can be customised with the `RevInsight.RevenueInsightProvider` Apex interface.
- Related recipe: *revenue-cloud-promotions-automatic-coupon* (coupon promotion pattern).
