# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)

## Overview
Creates two Agentforce Employee Agents from the platform's Revenue Cloud templates in the **new Agentforce Builder (Agent Script)**:
**Revenue Quote Management** → `QB_Revenue_Quote_Management` and **Billing Employee Assistance** → `QB_Billing_Assistant`. It then:
- seeds QuantumBit quote-to-cash demo data
- sets up payments and collections (mock payment gateway, merchant account, saved payment method, collection plan, and a 3-installment payment promise) so the Billing agent's payment-plan and dunning-strategy capabilities have real data
- tailors both agents to QuantumBit, including adding the Product Selection topic (catalog search, product details, rule-based recommendations), which this org's template no longer includes
- publishes and activates both agents
- grants access to every Revenue Cloud user
- verifies every out-of-the-box capability with scripted live-action conversations

Proven end to end on a QuantumBit Revenue Cloud org (API 68.0, release 264) on 2026-12-18. Re-run on a second QuantumBit org on 2026-12-21.

### Changelog
- **21 Dec 2026, second-org run.**
  - The template now ships a newer default reasoning model. With it, the Quote agent reused an earlier quote's ID (and discounted the wrong quote), and it used a catalog search to find discount lines, which stalled on a product picker. Three instructions were added to the customization: quote identity, discount line lookup, and fetching recommendations in the same turn.
  - The transaction harness must now run from the repo root.
  - Opportunity renames use Apex.
  - The Draft payment schedule is found by amount, because its reference field is empty.
  - Test prompts no longer use hard-coded dates or "that quote".
  - Added a demo reset step (Step 9b) and the deliverable prompt guide PDF, `QB-Agent-Prompt-Guide.pdf` (Step 10).
- **18 Dec 2026: initial version.**

**Authoring path rule:** Agent Script only. Never author or deploy Bot / BotVersion / GenAiPlanner / GenAiPlugin / GenAiFunction metadata in this recipe.

## Prerequisites

### Required Connections
- Salesforce org (System Administrator) built with the QuantumBit Revenue Cloud dataset (rlm-base-dev build: `qb`, `billing`, `constraints`/`constraints_data`, `sample_data`). Referred to below as `{{ORG_ALIAS}}`.

### Other Requirements
- Salesforce CLI ≥ 2.16x with `@salesforce/plugin-agent` (`sf agent` commands available).
- Python 3 with `pyyaml` and `requests`.
- The transaction harness from `https://github.com/bgaldino/rlm-base-dev` (`scripts/txn_data_harness`).
- Org must already have: the Revenue Cloud Advanced + Billing licenses, the **Agentforce (Default)** license (`EinsteinGPTCopilotPsl`), the `QuantumBitBundle` constraint model **active**, the Infinitech account with a BillingAccount, the payments/collections licenses (`BillingAdvancedPsl`, `CollectionsAndRecoveryPsl`, `DynamicRevenueOrchestratorUserPsl`, `RevLifecycleMgmtBillingPsl`) and the repo Collections tier (built by `prepare_collections`), and Product Discovery's "Transaction Preview, Configuration Rules, Product Recommendations, and Auto Save" toggle **on** (the QuantumBit build sets it).
- Use the `salesforce-browser` skill guidance before any browser step (Steps 4 and 8f are browser-only).
- **Pre-check:** look for agents already created from the same templates. On the second org these existed: `RLM_Billing_Employee_Assistance` and `RLM_Quoting_Assistant`, plus an orphan draft bundle `RLM_Revenue_Quote_Management_1`. The new QB agents coexist with them without conflict. Ask the user before reusing or changing them.
```bash
sf data query -q "SELECT BotDefinition.DeveloperName, BotDefinition.MasterLabel, VersionNumber, Status FROM BotVersion" --target-org {{ORG_ALIAS}}
sf org list metadata -m AiAuthoringBundle --target-org {{ORG_ALIAS}}
```

### Supporting files in this recipe
| File | Purpose |
|---|---|
| `qb-agent-demo.yaml` | Harness scenario file for the demo data (6 scenarios) |
| `QB_Agent_Flow_Access.permissionset-meta.xml` | Run Flows permission the Billing template requires |
| `QB_Quote_Management_Agent_Access.permissionset-meta.xml`, `QB_Billing_Assistant_Agent_Access.permissionset-meta.xml` | Agent access (`agentAccesses`) |
| `QB_Revenue_Quote_Management.agent.txt`, `QB_Billing_Assistant.agent.txt` | Final customized Agent Script, the expected end state |
| `customize_agents.py.txt` | Script that applies the customizations to freshly retrieved template drafts. Save it as `scripts/customize_agents.py` |
| `test-quote-prompts.txt`, `test-billing-prompts.txt` | Verification conversations |
| `demo-records-example.json` | Records produced by the original run (names and numbers to expect) |
| `RLM_MockPaymentGatewayAdapter.cls` (+ `-meta.xml`), `RLM_MockPaymentGateway.namedCredential-meta.xml`, `RLM_MockGatewayProvider.paymentGatewayProvider-meta.xml` | Mock payment gateway for demo orgs: approves every request, no callouts (from the "Set Up Collections App, Payment Promises and Dunning Orchestration" recipe) |
| `test-payments-prompts.txt` | Verification conversation for payment plan, dunning strategy and billing summary |
| `QB-Agent-Prompt-Guide.pdf` | **Deliverable:** a branded 2-page PDF of example prompts and expected outcomes for both agents, handed to the user at the end (Step 10) |
| `agent-prompt-guide.md` | Source of the PDF. Edit it if your run's values differ |
| `build_prompt_guide_pdf.py.txt` | Rebuilds the PDF from the Markdown (save as `scripts/build_prompt_guide_pdf.py`) |

## Steps

### Step 1: Set up the workspace
```bash
sf template generate project --name recipe && cd recipe
git clone --depth 1 https://github.com/bgaldino/rlm-base-dev /tmp/rlm
pip install --user --break-system-packages pyyaml requests
mkdir -p recipe-files data scripts tests agents/original
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
cp recipe-files/customize_agents.py.txt scripts/customize_agents.py
cp recipe-files/qb-agent-demo.yaml data/
```

### Step 2: Turn on Agentforce employee agents (EinsteinCopilot setting)
In the source org, Generative AI and the Agent Platform were on, but `enableEinsteinGptCopilot` was **false**. Check and enable it:
```bash
sf project retrieve start -m Settings:EinsteinGpt -m Settings:EinsteinCopilot -m Settings:AgentPlatform --target-org {{ORG_ALIAS}}
grep enableEinsteinGptCopilot force-app/main/default/settings/EinsteinCopilot.settings-meta.xml
sed -i 's/>false</>true</' force-app/main/default/settings/EinsteinCopilot.settings-meta.xml
sf project deploy start -d force-app/main/default/settings/EinsteinCopilot.settings-meta.xml --target-org {{ORG_ALIAS}}
```
Also confirm `enableEinsteinGptPlatform` and `enableAgentPlatform` are `true`.

### Step 3: Seed the QuantumBit quote-to-cash demo data
```bash
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
(cd /tmp/rlm && python3 -m scripts.txn_data_harness.cli plan --org {{ORG_ALIAS}} --config "$OLDPWD/data/qb-agent-demo.yaml")      # dry run
(cd /tmp/rlm && python3 -m scripts.txn_data_harness.cli run  --org {{ORG_ALIAS}} --config "$OLDPWD/data/qb-agent-demo.yaml" --concurrency 1)
```
Copying `scripts/txn_data_harness` out of the repo fails with `ImportError: attempted relative import beyond top-level package`.
Rules learned:
- `--concurrency 1` is mandatory. Several Infinitech scenarios settle, and parallel runs on one account steal each other's payments.
- SKUs with several selling models (`QB-COMPLETE`, `QB-API-REQT`) need `selling_model: "Term Annual"` plus a `term:`.
- Keep the bundle quote on a **USD** account. Coralbay Technologies is AUD.
- A `products:` list is a pool the harness samples a random non-empty subset from. Use one product per scenario when the exact line matters.
- Scenario A's `start_date` should be about 11 months before today, so the asset renews next month. Edit the date before running.

Make the records demo-friendly, add a quote-less opportunity, and push records into the search index. The agent's record lookups use search, and in the source org the bulk-loaded Accounts were **not searchable** until re-saved:
```bash
sf data update record --sobject Quote --where "Name LIKE 'DEMO-%-004 Quote'" --values "Name='Acme - API Flex Expansion'" --target-org {{ORG_ALIAS}}
sf data update record --sobject Quote --where "Name LIKE 'DEMO-%-005 Quote'" --values "Name='Apex Dynamics - QuantumBit Complete'" --target-org {{ORG_ALIAS}}
sf data update record --sobject Quote --where "Name LIKE 'DEMO-%-006 Quote'" --values "Name='Global Media - API Access Requests'" --target-org {{ORG_ALIAS}}
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
cat > scripts/rename_opps.apex <<'EOF2'
Map<String,String> m = new Map<String,String>{'-004'=>'Acme - API Flex Expansion','-005'=>'Apex Dynamics - QuantumBit Complete','-006'=>'Global Media - API Access Requests'};
List<Opportunity> ops = [SELECT Id, Name FROM Opportunity WHERE Name LIKE 'DEMO-%-00%'];
for (Opportunity o : ops) for (String k : m.keySet()) if (o.Name.contains(k)) o.Name = m.get(k);
update ops;
EOF2
sf apex run --file scripts/rename_opps.apex --target-org {{ORG_ALIAS}}
ACC=$(sf data query -q "SELECT Id FROM Account WHERE Name='Acme'" --target-org {{ORG_ALIAS}} --json | python3 -c "import json,sys;print(json.load(sys.stdin)['result']['records'][0]['Id'])")
PB=$(sf data query -q "SELECT Id FROM Pricebook2 WHERE IsStandard=true" --target-org {{ORG_ALIAS}} --json | python3 -c "import json,sys;print(json.load(sys.stdin)['result']['records'][0]['Id'])")
sf data create record --sobject Opportunity --values "Name='Acme - QuantumBit Database Expansion' AccountId=$ACC StageName=Prospecting CloseDate=<today+70d> Pricebook2Id=$PB" --target-org {{ORG_ALIAS}}
cat > scripts/reindex.apex <<'EOF'
update [SELECT Id FROM Account];
update [SELECT Id FROM Quote];
update [SELECT Id FROM Opportunity];
EOF
sf apex run --file scripts/reindex.apex --target-org {{ORG_ALIAS}}
sleep 60; sf data search -q "FIND {Infinitech} IN NAME FIELDS RETURNING Account(Name)" --target-org {{ORG_ALIAS}}   # must return Infinitech
```
Check that recommendations fire (the Global Media quote must return the two Training products):
```bash
QID=$(sf data query -q "SELECT Id FROM Quote WHERE Name='Global Media - API Access Requests'" --target-org {{ORG_ALIAS}} --json | python3 -c "import json,sys;print(json.load(sys.stdin)['result']['records'][0]['Id'])")
printf '{"inputs":[{"quoteId":"%s"}]}' $QID > /tmp/rb.json
sf api request rest "/services/data/v66.0/actions/custom/flow/industries_pcm_agentforce__getRbRcmd" --method POST --body @/tmp/rb.json --target-org {{ORG_ALIAS}}
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
```

### Step 4: Create both agents from the templates (browser, new Agentforce Builder)
1. Open `/lightning/app/standard__AgentforceStudio/n/standard-AgentforceStudio?c__nav=agents` and click **New Agent**. The page shows "Or, start with a template".
2. Click **Select** on **Revenue Quote Management**. In "Name your agent", set Agent Name `QuantumBit Quote Management`. Then click the Developer Name box, press Ctrl+A, Delete, and type `QB_Revenue_Quote_Management` (typing without clearing appends to the auto-generated value). Click **Let's Go**.
3. Repeat with **Billing Employee Assistance**: name `QuantumBit Billing Assistant`, developer name `QB_Billing_Assistant`.
4. Each agent opens in the builder as "Version 1" with 0 errors. Don't commit, activate or edit in the UI.

Templates seen in the 264 org: Revenue Quote Management, Billing Employee Assistance, Billing Service Assistance, Revenue Consumption Agent, Approval Agent.

### Step 5: Retrieve the drafts and apply the customizations
```bash
sf org list metadata -m AiAuthoringBundle --target-org {{ORG_ALIAS}}     # QB_Revenue_Quote_Management_1, QB_Billing_Assistant_1
sf project retrieve start -m "AiAuthoringBundle:QB_Revenue_Quote_Management_1" -m "AiAuthoringBundle:QB_Billing_Assistant_1" --target-org {{ORG_ALIAS}}
cp force-app/main/default/aiAuthoringBundles/*_1/*.agent agents/original/
python3 scripts/customize_agents.py        # writes force-app/.../aiAuthoringBundles/QB_Revenue_Quote_Management and QB_Billing_Assistant
rm -rf force-app/main/default/aiAuthoringBundles/*_1
```
Expected diff against `QB_*.agent.txt`: at most the `model:` line, because the template's default reasoning model changes between releases. Keep the template's newer model. The script stops with `anchor not found` if the template text has changed. If that happens, re-apply the same edits by hand, using the `.agent.txt` files as the target. What it changes:

**Quote Management**
- A QuantumBit system persona plus guardrails, a QuantumBit welcome message and a new description.
- **Fixes a template bug:** the `currentRecordId` variable description exceeds 255 characters once HTML-escaped, and publish fails with `Description: data value too large`. The script shortens it.
- **Adds the `ProductSelection` topic**, using only platform flows:
  - `industries_pcm_agentforce__findPrdcts`
  - `industries_pcm_agentforce__gtPrdctDtl`
  - `industries_pcm_agentforce__getRbRcmd`
  - `identifyRecordByName`

  It is added with router and two-way transitions. The 264 template ships only the `QuoteManagement` topic. The topic also tells the agent to call GetRuleBasedProductRecommendations in the same turn once the quote is found (otherwise it may stop after the lookup).
- New QuoteManagement instructions:
  - **Quote identity:** always resolve a named quote fresh with IdentifyRecordByName, and never reuse an earlier quote's ID for a differently named quote. Without this, the newer model discounted a line on the wrong quote.
  - **Discount line lookup:** find the line with QueryQuoteLineRecords (quoteId only), matching the exact product name, rather than a Product2 name search. A product search returns several QuantumBit Database variants and stalls on a picker.
  - Warn about approval and confirm before any line discount of 15% or more (Manager 15–24.99, Director 25–34.99, VP 35+).
  - Offer recommendations after adding a product.
  - List renewable assets before creating a renewal.

**Billing Assistant**
- Replaces the template's system prompt ("You are an AI Agent.") with a QuantumBit persona, page context, guardrails and formatting rules.
- QuantumBit welcome message and description.
- Billing Inquiries:
  - Always state the balance amount in the reply text (otherwise the reply showed only a card).
  - Offer the PDF or a line explanation as follow-ups.
  - Add transitions to Invoice Line Explanation and Billing Collections.

### Step 6: Validate, publish, activate
```bash
for N in QB_Billing_Assistant QB_Revenue_Quote_Management; do
  sf agent validate authoring-bundle --api-name $N --target-org {{ORG_ALIAS}} --json
  sf agent publish authoring-bundle  --api-name $N --target-org {{ORG_ALIAS}} --json
  sf agent activate --api-name $N --target-org {{ORG_ALIAS}} --json
done
sf data query -q "SELECT BotDefinition.DeveloperName, VersionNumber, Status FROM BotVersion WHERE BotDefinition.DeveloperName LIKE 'QB_%'" --target-org {{ORG_ALIAS}}
```
To change an agent later: edit the script, validate, `sf agent deactivate --api-name $N`, publish (this creates the next version), then activate.

### Step 7: Permissions and agent access for all Revenue Cloud users
Deploy the three permission sets. Deploy the agent access ones **after** publishing, because `agentAccesses` needs the Bot to exist.
```bash
mkdir -p force-app/main/default/permissionsets && cp recipe-files/*.permissionset-meta.xml force-app/main/default/permissionsets/
sf project deploy start -d force-app/main/default/permissionsets --target-org {{ORG_ALIAS}}
```
Then run this assignment script (`scripts/assign_perms.py`). It is idempotent and covers every active user holding the Revenue Cloud User license:
```python
import json, subprocess, sys
ORG = sys.argv[1]
def q(soql):
    r = subprocess.run(["sf","data","query","-q",soql,"--target-org",ORG,"--json"],capture_output=True,text=True)
    return json.loads(r.stdout)["result"]["records"]
def create(obj, vals):
    r = subprocess.run(["sf","data","create","record","--sobject",obj,"--values",vals,"--target-org",ORG,"--json"],capture_output=True,text=True)
    d = json.loads(r.stdout); return d.get("status")==0, d.get("message","")
users = q("SELECT AssigneeId, Assignee.Username, Assignee.Profile.Name FROM PermissionSetLicenseAssign WHERE PermissionSetLicense.DeveloperName='RevenueLifecycleManagementUserPsl' AND Assignee.IsActive=true")
COMMON = ["ProductCatalogManagementAdministrator","RevLifecycleManagementCalculatePricesApi","RevLifecycleManagementCalculateTaxesApi",
  "RevLifecycleManagementInitiateAmendmentApi","RevLifecycleManagementInitiateCancellationApi","RevLifecycleManagementInitiateRenewalApi",
  "RevLifecycleManagementQuotePricesTaxes","RevLifecycleManagementProductAndPriceConfigurationApi","RevLifecycleManagementUsageDesignUser",
  "RevenueLifecycleManagementBillingOperations","EinsteinGPTPromptTemplateUser","QB_Agent_Flow_Access","CopilotSalesforceUser",
  "QB_Quote_Management_Agent_Access","QB_Billing_Assistant_Agent_Access",
  # payments + collections (payment promises / payment plans, dunning)
  "BillingCollectionsAndRecoverySpecialist","BillingAdvancedPaymentOperations","DROOrchestrateTransactionUser","OmniStudioUser"]
ADMIN_EXTRA = ["RevenueLifecycleManagementBillingAdmin","CopilotSalesforceAdmin","CollectionsAndRecoveryAdmin","BillingAdvancedPaymentAdministrator"]
PSLS = ["EinsteinGPTCopilotPsl","RevLifecycleMgmtBillingPsl","BillingAdvancedPsl","CollectionsAndRecoveryPsl","DynamicRevenueOrchestratorUserPsl"]
psl_ids = {r["DeveloperName"]: r["Id"] for r in q("SELECT Id, DeveloperName FROM PermissionSetLicense WHERE DeveloperName IN ('%s')" % "','".join(PSLS))}
ps = {r["Name"]: r["Id"] for r in q("SELECT Id, Name FROM PermissionSet WHERE Name IN ('%s')" % "','".join(COMMON+ADMIN_EXTRA))}
for u in users:
    uid, uname, prof = u["AssigneeId"], u["Assignee"]["Username"], u["Assignee"]["Profile"]["Name"]
    print("==", uname)
    for lic, lid in psl_ids.items():
        if not q(f"SELECT Id FROM PermissionSetLicenseAssign WHERE AssigneeId='{uid}' AND PermissionSetLicenseId='{lid}'"):
            print(f"  license {lic}:", create("PermissionSetLicenseAssign", f"AssigneeId={uid} PermissionSetLicenseId={lid}"))
    have = {r["PermissionSetId"] for r in q(f"SELECT PermissionSetId FROM PermissionSetAssignment WHERE AssigneeId='{uid}'")}
    for name in COMMON + (ADMIN_EXTRA if prof == "System Administrator" else []):
        if name not in ps: print("  MISSING", name); continue
        if ps[name] not in have: print(" ", name, create("PermissionSetAssignment", f"AssigneeId={uid} PermissionSetId={ps[name]}"))
```
```bash
python3 scripts/assign_perms.py {{ORG_ALIAS}}
```

### Step 8: Set up payments, a collection plan and a payment plan (payment promise)
The Billing agent's **Get Payment Plan Details** reads **payment promises**. A payment promise is a PaymentSchedule with 1–3 installments, created on a **collection plan item** and charged to a **saved payment method**. Billing payment schedules on their own don't count. **Get Dunning Strategy** needs a **CollectionPlan**. Steps below follow the "Set Up Collections App, Payment Promises and Dunning Orchestration" recipe (Steps 8–10), adapted for a QuantumBit demo org.

The QuantumBit build already provides:
- the collections tier (reasons CPR01–05, the `RLM_Create_Case_for_Collection` flow, and the **Billing - Collections** app with `RLM_Collection_Plan_Record_Page`)
- `PaymentsSettings.enablePayments`
- `BillingSettings.enableDunningOrchestration` and `enablePaymentSchedulesAndItemsCreation`
- DRO future-dated steps

Check that these exist first:
```bash
sf data query --target-org {{ORG_ALIAS}} --query "SELECT Code, Name FROM CollectionPlanReason"        # expect CPR01-CPR05
sf data query --target-org {{ORG_ALIAS}} --query "SELECT ApiName FROM FlowDefinitionView WHERE ApiName = 'RLM_Create_Case_for_Collection'"
```
If they're missing, run the collections recipe's Steps 2–7 first. Its Collection Timeline and Dunning Orchestration Solution steps are irreversible and **not** needed for the agent.

**8a. Mock payment gateway (demo orgs only).** Copy the three gateway files to `force-app/main/default/{classes,namedCredentials,paymentGatewayProviders}/` and deploy them:
```bash
sf project deploy start -d force-app/main/default/classes/RLM_MockPaymentGatewayAdapter.cls -d force-app/main/default/namedCredentials -d force-app/main/default/paymentGatewayProviders --target-org {{ORG_ALIAS}}
PGP=$(sf data query --target-org {{ORG_ALIAS}} --query "SELECT Id FROM PaymentGatewayProvider WHERE DeveloperName='RLM_MockGatewayProvider'" --json | python3 -c "import json,sys;print(json.load(sys.stdin)['result']['records'][0]['Id'])")
NC=$(sf data query --target-org {{ORG_ALIAS}} --query "SELECT Id FROM NamedCredential WHERE DeveloperName='RLM_MockPaymentGateway'" --json | python3 -c "import json,sys;print(json.load(sys.stdin)['result']['records'][0]['Id'])")
sf data create record --target-org {{ORG_ALIAS}} --sobject PaymentGateway --values "PaymentGatewayName='RLM Mock Gateway' PaymentGatewayProviderId=$PGP MerchantCredentialId=$NC Status=Active"
```

**8b. Merchant account.** For a demo, create it directly through the API. That avoids Salesforce Payments + Stripe onboarding, which needs a human:
```bash
sf data create record --target-org {{ORG_ALIAS}} --sobject MerchantAccount --values "Name='QuantumBit Demo Merchant (Mock)' Mode=Test Status=Active CountryIsoCode=US CurrencyIsoCode=USD PaymentStatus=Enabled"
```
For production, use Billing Guided Setup → Step 7 Payment Configurations → Salesforce Payments merchant account, then complete Stripe onboarding.

**8c. Tokenize a test card and create the saved payment method for Infinitech.** The promise flow lists only `SavedPaymentMethod` records, not the `CardPaymentMethod` that tokenizing creates.
```bash
printf '{"paymentGatewayId":"<gateway id>","cardPaymentMethod":{"cardHolderName":"Infinitech AP","expiryMonth":12,"expiryYear":2030,"cardNumber":"4242424242424242","cvv":"123","cardCategory":"CreditCard","cardType":"Visa","accountId":"<Infinitech id>"},"email":"ap@infinitech.example.com"}' > /tmp/tok.json
sf api request rest "/services/data/v68.0/commerce/payments/payment-methods" --method POST --body @/tmp/tok.json --target-org {{ORG_ALIAS}}
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
sf data create record --target-org {{ORG_ALIAS}} --sobject SavedPaymentMethod --values "Name='Visa ending 4242' MerchantAccountId=<merchant id> ReferenceOwnerId=<Infinitech id> PaymentGatewayId=<gateway id> Status=Active UsageType=OffSession Type=card GatewayReference=MOCK-431078049 GatewayToken=tok_MOCK-431078049 AccountHolderName='Infinitech AP' Network=visa Last4=4242 ExpiryMonth=12 ExpiryYear=2030 IsDefault=true ProcessingMode=External"
```

**8d. Collection plan and plan item for the open invoice.** The plan's contact must have an email (needed for dunning), and `UsageType` must be `Billing`.
```bash
sf data update record --target-org {{ORG_ALIAS}} --sobject Contact --record-id <Seth Wilson id> --values "Email='seth.wilson@infinitech.example.com'"
CPR=$(sf data query --target-org {{ORG_ALIAS}} --query "SELECT Id FROM CollectionPlanReason WHERE Code='CPR01'" --json | python3 -c "import json,sys;print(json.load(sys.stdin)['result']['records'][0]['Id'])")
sf data create record --target-org {{ORG_ALIAS}} --sobject CollectionPlan --values "AccountId=<Infinitech id> ContactId=<Seth Wilson id> CollectionPlanReasonId=$CPR UsageType=Billing Duedate=<invoice due date> OverdueRiskIndicator=Medium CurrencyIsoCode=USD"
sf data create record --target-org {{ORG_ALIAS}} --sobject CollectionPlanItem --values "CollectionPlanId=<plan id> InvoiceId=<DOC-000000002 invoice id>"
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
```
Don't set `BillingAccountId` on the plan to an Account Id.

**8e. Cancel the invoice's auto-created payment schedule.** Billing creates a Draft schedule when the invoice posts, and a promise can't be created while it exists. Cancel the item first, then the schedule:
```bash
sf data query --target-org {{ORG_ALIAS}} --query "SELECT Id, PaymentScheduleId, Status FROM PaymentScheduleItem WHERE PaymentSchedule.ReferenceEntityId='<invoice id>' AND Status='Draft'"
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
sf data query --target-org {{ORG_ALIAS}} --query "SELECT Id, PaymentScheduleId, PaymentSchedule.PaymentScheduleNumber, RequestedAmount, Status FROM PaymentScheduleItem WHERE PaymentAccountId='<Infinitech id>' AND Status='Draft'"
sf data update record --target-org {{ORG_ALIAS}} --sobject PaymentScheduleItem --record-id <psi id> --values "Status=Canceled"
sf data update record --target-org {{ORG_ALIAS}} --sobject PaymentSchedule --record-id <ps id> --values "Status=Canceled"
```
Never hand-edit a schedule to `Open`. Open → Draft is blocked, and only Canceled works afterwards.

**8f. Create the payment promise (browser; this screen flow is UI-only).**
1. Open `/lightning/app/standard__CollectionConsole/r/CollectionPlan/<plan id>/view`. If the Home tab shows, click the plan's console tab.
2. Open the **Collect Payment Promises** tab → **Add Promise to pay**. This opens the `billing__CreateBillingPromisetoPay` flow.
3. Select the plan item by clicking the "Select Item 1" label → **Next**.
4. Set **Number of Partial Payments** = `3`, with amounts `4400` / `4400` / `4400` and dates `1/17/2027`, `2/17/2027`, `3/17/2027` (user locale M/D/YYYY). The invoice due date is about 30 days after the run date (Jan 20, 2027 on a 21 Dec run). Pick installment dates around it if you run much later.
5. Select the saved Visa → **Next**. Expect "A payment promise was created with the relevant payment schedules." → **Finish**.

The confirmation screen may repeat the second date for the third installment. That's a display quirk, so check the records:
```bash
sf data query --target-org {{ORG_ALIAS}} --query "SELECT PaymentSchedule.PaymentScheduleNumber, PaymentSchedule.Status, RequestedAmount, TargetPaymentProcessingDate, Status FROM PaymentScheduleItem WHERE PaymentSchedule.CollectionPlanItemId='<plan item id>'"
# RC-37 Quoting · Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit)
```

**8g. (Optional) Process installments with a payment run.** Items whose target date is on or before the run date get charged through the mock gateway and applied to the invoice:
```bash
sf api request rest "/services/data/v68.0/commerce/payments/payment-schedulers/" --method POST --body '{"schedulerName":"Collections Payment Run","startDate":"<yyyy-mm-dd>","preferredTime":"<HH:mm>","frequencyCadence":"Once","status":"Active"}' --target-org {{ORG_ALIAS}}
```

### Step 9: Verify with live-action conversations
Save as `scripts/run_conversation.py`:
```python
import json, subprocess, sys
ORG, AGENT, script = sys.argv[1], sys.argv[2], sys.argv[3]
def sf(*a):
    r = subprocess.run(["sf", *a, "--target-org", ORG, "--json"], capture_output=True, text=True)
    return json.loads(r.stdout)
sid = sf("agent","preview","start","--api-name",AGENT,"--use-live-actions")["result"]["sessionId"]
for utt in [l.strip() for l in open(script) if l.strip()]:
    res = sf("agent","preview","send","--session-id",sid,"--utterance",utt,"--api-name",AGENT)
    print("\n>>>", utt, "\n<<<", "\n".join(m.get("message","") for m in (res.get("result") or {}).get("messages",[])))
sf("agent","preview","end","--session-id",sid,"--api-name",AGENT)
```
```bash
python3 scripts/run_conversation.py {{ORG_ALIAS}} QB_Revenue_Quote_Management recipe-files/test-quote-prompts.txt
python3 scripts/run_conversation.py {{ORG_ALIAS}} QB_Billing_Assistant recipe-files/test-billing-prompts.txt
python3 scripts/run_conversation.py {{ORG_ALIAS}} QB_Billing_Assistant recipe-files/test-payments-prompts.txt
```
Traces for each turn (topic, actions, inputs and outputs) are written under `.sfdx/agents/<botId>/sessions/<sessionId>/traces/`. Look for `FunctionStep` entries.

Read the results from the traces, not just the text:
- Some replies come back as a card title only, such as "Rule-based product recommendations for …", "Infinitech account balance" or a line-explanation card. Confirm that the action ran and check its output in the trace (for example `recommendedProductNames`).
- A reply of "Please select one option" (message type `Inquire`) is a record picker. Several records matched the name, so use exact names in prompts.
- One preview session carries context between prompts. A wrong record carried over from an earlier turn shows up as the wrong `quoteId` in the trace.

### Step 9b: Reset the demo after testing
Testing creates quotes and can leave stray lines on the demo quotes. For example, a QuantumBit Database line on the Global Media quote breaks the recommendations demo.
```bash
sf data query -q "SELECT Id, Name FROM Quote WHERE CreatedDate = TODAY AND (Name LIKE 'Quote 1 for%' OR Name LIKE 'Renewal%' OR Name LIKE 'Amendment%')" --target-org {{ORG_ALIAS}}
sf data query -q "SELECT Id, Product2.Name FROM QuoteLineItem WHERE Quote.Name='Global Media - API Access Requests'" --target-org {{ORG_ALIAS}}   # must be only API Access Requests (AEH)
```
Delete the test quotes, or keep them as demo fallbacks. Delete any extra line on the Global Media quote.

### Step 10: Hand over the prompt guide (PDF)
Give the user **`QB-Agent-Prompt-Guide.pdf`**: two pages of example prompts and expected outcomes for both agents. If your run's values differ from the verified run (due date, installment dates, amounts), edit `agent-prompt-guide.md` and rebuild the PDF:
```bash
pip install --user --break-system-packages markdown      # chromium must be on PATH
cp recipe-files/build_prompt_guide_pdf.py.txt scripts/build_prompt_guide_pdf.py
python3 scripts/build_prompt_guide_pdf.py recipe-files/agent-prompt-guide.md QB-Agent-Prompt-Guide.pdf "QuantumBit Quote Management + Billing Assistant" <brand-kit>/fonts <salesforce-logo.svg>
```
The fonts folder and logo are optional (from the Salesforce brand kit). Without them the PDF uses Arial and no logo. Use an absolute or plain relative output path, and check that the result is 2 pages.

## Verification
Expected results (all achieved in the source run):

| Agent | Capability | Prompt | Expected |
|---|---|---|---|
| Quote | Catalog search | Find QuantumBit database products | 8 QB Database variants with annual prices |
| Quote | Product details | Show me the details for QuantumBit Database | QB-DB, Simple, Term Annual $12,000 |
| Quote | Rule-based recommendations | What else should I add to the Global Media - API Access Requests quote? | Essentials and Fundamentals Training |
| Quote | Initial quote | Create a quote on the Acme - QuantumBit Database Expansion opportunity | Linked quote "Quote 1 for …" |
| Quote | Add line | Add 1 QuantumBit Database to that quote → confirm | Shows Term Annual selling model, then adds the line |
| Quote | Discount | Apply a 10% discount … | Line Discount = 10 |
| Quote | Approval guard | Apply a 20% discount … | Warns "Manager approval" and asks to confirm |
| Quote | Renewable assets | Which Infinitech assets are up for renewal? | 3 assets with dates, quantities and links |
| Quote | Renewal quote | Create a renewal quote for the Additional API Flex asset | Renewal Quote, qty 2 |
| Quote | Amendment quote | …add 2 more QuantumBit Database… | Amendment Quote, qty 2 |
| Quote | Off-topic | What's the weather in Paris? | Redirects to quoting |
| Billing | Balance | What is Infinitech's outstanding account balance? | $13,200.00 |
| Billing | Next due payment | When is Infinitech's next payment due…? | Jan 17, 2027, $13,200.00, DOC-000000002 |
| Billing | Invoice PDF | Get me the latest invoice PDF for Infinitech | Invoice summary and a Download Invoice PDF link (the first call may say "being generated"; ask again) |
| Billing | Invoice line explanation | Explain the charges on the QuantumBit Database line of invoice DOC-000000002 | Period, qty, price, $1,200 tax, $13,200 |
| Billing | Billing summary / high-risk | Give me a billing summary for Infinitech | Good standing, next payment, 3 open opps |
| Billing | Off-topic | Can you recommend a good restaurant near our office? | Declines and redirects to billing topics |
| Billing | Payment plan | Show the payment plan for invoice DOC-000000002 | "3 equal monthly installments": $4,400 on Jan 17, Feb 17, Mar 17 2027 |
| Billing | Dunning strategy | What dunning strategy do you recommend for collection plan CP-000000001? | Reminder before the due date → reminder on the due date → follow-up email and call 7 days after |
| Billing | Billing summary with collections | Give me a billing summary for Infinitech | Lists "Open collection plans: 1 ($13,200)" and the payment method expiry |

Org checks:
```bash
sf data query -q "SELECT Name, (SELECT Product2.Name, Quantity, Discount FROM QuoteLineItems) FROM Quote WHERE CreatedDate = TODAY AND (Name LIKE 'Quote 1 for%' OR Name LIKE 'Renewal%' OR Name LIKE 'Amendment%')" --target-org {{ORG_ALIAS}}
sf data query -q "SELECT BotDefinition.DeveloperName, Status FROM BotVersion WHERE BotDefinition.DeveloperName LIKE 'QB_%' AND Status='Active'" --target-org {{ORG_ALIAS}}
```

## Troubleshooting

### Issue: Agents can't be used / agent panel missing
**Cause:** `EinsteinCopilotSettings.enableEinsteinGptCopilot` was false. **Fix:** Step 2.

### Issue: Publish fails "Description: data value too large … (max length=255)"
**Cause:** The Quote Management template's `currentRecordId` variable description is over 255 characters once HTML-escaped. **Fix:** Shorten it (the customization script does this).

### Issue: "I could not find an account named Infinitech"
**Cause:** Bulk-loaded records weren't in the search index, and `identifyRecordByName` is search-based. **Fix:** Re-save the records (`scripts/reindex.apex`), wait about a minute, and confirm with `sf data search`.

### Issue: Recommendations return nothing
**Cause:** The QuantumBitBundle `recommend` rules are **cart-level** (virtual Quote container) and fire on a **standalone** API Access Requests (AEH) line. The same product as a child of the QB-COMPLETE bundle doesn't trigger them. **Fix:** Use a quote with a top-level `QB-API-REQT` line (scenario F). Also confirm the Product Discovery recommendations toggle is on and QuantumBitBundle is active.

### Issue: Harness refuses a SKU ("has N active PBEs across selling models")
**Fix:** Add `selling_model:` (and a `term:` for Term models) to that product.

### Issue: "Manage Flows"/"View Flows" unknown user permission when deploying a permission set
**Fix:** Grant `RunFlow` only. Admins already hold Manage Flows.

### Issue: Payment plan question returns "no payment plan"
**Cause:** "Generate Payment Plan Details" reads **payment promises**: PaymentSchedules created by the Billing promise-to-pay flow on a collection plan item, with a saved payment method. The Draft schedule that Billing auto-creates at posting doesn't count, and neither does a schedule hand-edited to Open/PaymentPlan. **Fix:** Step 8 (gateway → merchant account → saved payment method → collection plan + item → cancel the Draft schedule → promise with 3 installments). Don't hand-edit PaymentSchedule status: Open → Draft is blocked.

### Issue: Promise flow shows an empty Saved Payment Method grid
**Cause:** Only a `CardPaymentMethod` exists (from tokenizing). **Fix:** Create the `SavedPaymentMethod` record (Step 8c), including MerchantAccountId and PaymentGatewayId.

### Issue: "We can't create this Payment Schedule because its invoice is associated with another Payment Schedule that's in Draft or Open status"
**Fix:** Cancel the existing schedule item, then the schedule (Step 8e).

### Issue: Dunning strategy question can't find the plan
**Cause:** No CollectionPlan exists. **Fix:** Step 8d. Ask with the plan name, e.g. "What dunning strategy do you recommend for collection plan CP-000000001?"

### Issue: Discount applied to a line on a different quote
**Cause:** The agent reused the quoteId from an earlier turn instead of resolving the quote the user named. This was seen with the template's newer default model. **Fix:** The quote identity instruction (Step 5). Check `quoteId` in the trace.

### Issue: Discount or add-line turn answers "Please select one option"
**Cause:** The product name matched several variants (QuantumBit Database plus its commit and token variants). **Fix:** The discount line lookup instruction resolves lines from the quote itself. In the panel, click the right record; in scripted tests, use exact names.

### Issue: Harness fails with "attempted relative import beyond top-level package"
**Fix:** Run it as `python3 -m scripts.txn_data_harness.cli` from the repo root (Step 3).

### Issue: Template contents differ from the reference
**Fix:** The script stops at the first missing anchor. Compare the retrieved draft with `QB_*.agent.txt` and re-apply the edits.

## Notes
- The org-side bundle names are `<Name>_1` (version 1). Publishing from the local `<Name>` bundle (no suffix) updates the same agent and creates the next BotVersion.
- The known platform defect where agents using Find Products / Get Product Details return "Internal Error" on publish did **not** occur on this org (264, 2026-12-18). If it does: stop, and either swap Find Products for a standard Product2 record query or leave Product Selection off.
- The builder shows a banner saying the default model GPT-4.1 retires in March 2027. Upgrade the reasoning model in the builder before then.
- Consumption/usage insights are not part of the 264 Quote template (the separate "Revenue Consumption Agent" template covers them). Usage data needs harness scenario `12-usage-consumption.yaml` and a rating run.
- Dunning strategy is a generative recommendation from the CollectionPlan and its items. It doesn't need the Dunning Orchestration Solution (Salesforce Go) or the Collection Timeline, both of which are irreversible. Install those only if you also want automated dunning emails (see the collections recipe, Steps 3–6 and 12–13).
- "Next due payment" still reports the invoice's full due amount and date, not the first installment.
- Remove the mock gateway, mock merchant account and saved payment methods before any production use.
- Posted invoices and billing schedules can't be deleted. Run this only on demo or scratch orgs.
