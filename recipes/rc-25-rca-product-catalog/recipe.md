# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)

## Overview
Interactively add products to the Revenue Cloud Advanced (RCA) Product Catalog Management (PCM) catalog of a target org and make them **quotable**. Supports **simple products and static (fixed-kit) bundles**. Products come from **(A) another connected Salesforce org** or **(B) an Excel workbook** built from the supplied template. Both paths produce the same workbook shape and share one validator, loader and verifier.

Out of scope: attributes, product classifications, configurable-bundle groups/cardinality, CML / configuration rules, pricing procedures.

End state per product:
- `Product2` is active
- `ProductSellingModelOption` exists for each selling model (at most one default)
- an active `PricebookEntry` exists per selling model × currency in the Standard Price Book, plus any custom book
- static bundle components are in place
- the product is optionally placed in a catalog/category
- pricing decision tables are refreshed and the search index rebuilt
- a test quote placed through Place Sales Transaction prices every line at its price book amount

Model patterns follow the bgaldino/rlm-base-dev repo (product-catalog-modeling, pricing-setup, sfdmu-data-plans, rlm-business-apis; QuantumBit `qb-pcm` / `qb-pricing` plans).

## Files in this recipe (flat layout)
Every file sits in **one folder, with no subfolders**, so the package survives being saved as a reference or re-zipped. Scripts are shipped as `.txt` because references don't accept executable files.

| File | What it is |
|---|---|
| `recipe.md` | This recipe (the scripts are also embedded at the end) |
| `README.md` | Package overview and setup |
| `rca-product-catalog-template.xlsx` | Blank Excel upload template |
| `mmtest-products.xlsx` | Filled example workbook (3 simple products + 1 static bundle) |
| `org-copy-extract.xlsx`, `org-copy-extract-report.json` | Example org-copy output and its conversion report |
| `build_template.py.txt`, `gen_template.py.txt`, `rca_loader.py.txt`, `org_copy.py.txt`, `verify.py.txt`, `bundle_quote.py.txt` | The scripts |
| `cleanup.apex.txt` | Removes test records (edit the SKU, catalog and price book lists first) |

**Set up the working folder:** copy every file into one folder (`{{WORK_DIR}}`, e.g. `rca-work/`), `cd` into it, and restore the script names:
```bash
for f in *.py.txt *.jsx.txt *.apex.txt; do [ -e "$f" ] && mv "$f" "${f%.txt}"; done
```
Run every command below from that folder. The scripts import each other from the same folder, and no subfolders are needed. If the files are missing, recreate them from the **Scripts** section.

## Prerequisites

### Required Connections
- **Target org**: Salesforce org (`salesforce-core`) with Revenue Cloud Advanced, Admin user
- **Source org** (path A only): a second `salesforce-core` connection (read-only access is enough)

### Other Requirements
- Revenue Cloud Advanced with **Product Catalog Management** and **Salesforce Pricing** turned on
- An active pricing procedure, and active pricing decision tables (`Price_Book_Entry_Decision_Table_v2` at minimum)
- The running user has Product Catalog Management Designer / Salesforce Pricing Design Time (or Admin) access
- The `Bundle to Bundle Component Relationship` product relationship type (seeded with PCM)
- Python 3 with `pandas` and `openpyxl`; the `sf` CLI authenticated to each connected org (connections handle this)
- Supporting files in this recipe:
  - `rca-product-catalog-template.xlsx`: the blank upload template
  - `mmtest-products.xlsx`: a filled example
  - `org-copy-extract.xlsx` + `-report.json`: an example org-copy output
- One working folder holding every file in this recipe (see **Files in this recipe**)

## Steps

### Step 1: Ask the setup questions (AskUserQuestion)
Ask these in order. Do not proceed past a question until it is answered.

1. **Target org**: which connected org receives the products. Never assume when several are connected.
2. **Source**: "Do you want to connect to another Salesforce org to copy the products, or upload them via an Excel sheet?"
   - **Excel** → go to Step 2A
   - **Org** → go to Step 2B
3. **Existing SKUs** (conflict policy): skip (default) / update / abort
4. **Price book**:
   - Standard only (default)
   - Standard + existing custom book (list active `Pricebook2`)
   - Standard + new custom book (ask the name)

   A Standard entry is always created, because custom entries require one.
5. **Currencies**: list the target's active `CurrencyType` codes.
   - Excel: rows are loaded as given
   - Org copy: "derive all target currencies from the target exchange rates" (default) or "copy source currencies only"

   Derived prices are estimates. Show them and confirm before loading.
6. **Catalog placement**: none / existing catalog+category (list `ProductCatalog`/`ProductCategory`) / new catalog+category (ask names; codes are generated).
7. **Test quote**: run the quotability test (default yes). At the end, ask whether to keep or delete the test quotes/accounts. Ask the same about any `MMTEST-` test products if Step 2 used the example workbook.

### Step 2A: Excel path
1. Refresh the template's dropdowns from the target org.
   - Optional but recommended: run `gen_template.py <target>`, which rewrites the `Lists` sheet with the target's selling models, families, currencies and price books.
   - Otherwise send `rca-product-catalog-template.xlsx` as is.
2. Deliver the template with **showAssets** (`file://<abs path>`, type `other`). Tell the user:
   - blue headers are required
   - delete the `EXAMPLE-` rows
   - fill Products → SellingModelOptions → PriceBookEntries (→ BundleComponents → CatalogPlacement)
   - upload the file back
3. When it arrives, copy it to `upload.xlsx` and continue at Step 3.

Template sheets (required = *):

| Sheet | Columns |
|---|---|
| Products | StockKeepingUnit*, Name*, ProductCode*, Type* (Simple/Bundle), Description, Family, IsActive*, IsAssetizable*, QuantityUnitOfMeasure, DisplayUrl, AvailabilityDate |
| SellingModelOptions | StockKeepingUnit*, SellingModelName*, SellingModelType* (OneTime/TermDefined/Evergreen), IsDefault* |
| PriceBookEntries | StockKeepingUnit*, SellingModelName*, PriceBookName*, CurrencyIsoCode*, UnitPrice*, IsActive* |
| BundleComponents | ParentSKU*, ChildSKU*, Quantity*, Sequence, DoesBundlePriceIncludeChild |
| CatalogPlacement | StockKeepingUnit*, CatalogCode*, CatalogName, CategoryCode*, CategoryName, ParentCategoryCode, IsPrimaryCategory |

Row 1 holds the headers and row 2 holds the help text. Data starts at row 3.

### Step 2B: Org-to-org copy path
1. If the source org is not connected, call **RequestConnection** (`salesforce-core`, reason "source org for product copy").
2. Ask for the product selection. Select **by SKU (or ProductCode when SKU is blank), never by Name**: names are not unique (one source had 5 products named "Remote Monitoring Subscription"). Offer helpers: list products by Family, by catalog/category, or "all products that already have a selling model":
   ```bash
   sf data query --target-org {{SOURCE_ORG_ALIAS}} -q "SELECT Product2.StockKeepingUnit, Product2.ProductCode, Product2.Name, Product2.Type, Product2.ConfigureDuringSale, ProductSellingModel.Name, IsDefault FROM ProductSellingModelOption ORDER BY Product2.Name"
   ```
3. Ask the copy-specific questions:
   - **Configurable bundles**: convert to static (keep default product components only; drop optional and classification components; pull default children into the copy automatically) or skip.
   - **Products with no selling model in the source**: default selling model (default `One-Time`).
   - **Non-standard source price books**: for each one used by the selection, ask whether to map it to a target book name (created if missing) or skip it. Entries with **no selling model** are legacy entries and are always skipped (they cannot be quoted in RCA).
   - **Catalogs to copy placements from** (by source catalog name). Source catalog/category codes are often blank, so codes are generated from the full path (`CAT-<CATALOG>-<PARENT>-<CATEGORY>`).
4. Run the extractor:
   ```bash
   python3 org_copy.py {{SOURCE_ORG_ALIAS}} {{TARGET_ORG_ALIAS}} copy.xlsx \
     --keys {{SKU_LIST}} --bundle-mode convert --default-model One-Time \
     --books '{"{{SOURCE_BOOK}}":"{{TARGET_BOOK}}"}' --currencies derive \
     --catalogs "{{SOURCE_CATALOG_NAME}}"
   ```
5. **Show the user the report** (`copy-report.json`):
   - converted bundles, dropped components, auto-added children
   - model remaps
   - skipped price entries
   - families missing in the target, key fallbacks, SKU conflicts

   Get explicit confirmation before loading. Converting configurable → static changes buyer behavior: optional parts can no longer be added.
6. Continue at Step 3 with `copy.xlsx`.

### Step 3: Resolve Family values
The validator warns when a `Family` value is not in the target's Product Family picklist. The value is stored, but it is hidden in the UI and breaks any filter that keys on it. For each missing value, ask whether to add it to the picklist, map it to an existing value, or leave it blank.
- **Map / blank**: edit the workbook Products sheet
- **Add**: retrieve the `Product2Family` standard value set, append the values, then deploy before loading:
  ```bash
  sf project retrieve start --metadata StandardValueSet:Product2Family --target-org {{TARGET_ORG_ALIAS}}
  # add <standardValue><fullName>NewValue</fullName><default>false</default><label>NewValue</label></standardValue>
  sf project deploy start --metadata StandardValueSet:Product2Family --target-org {{TARGET_ORG_ALIAS}}
  ```
  Do not drop existing values: a deploy without a value removes it from the picklist.

### Step 4: Validate (no writes)
```bash
python3 rca_loader.py {{TARGET_ORG_ALIAS}} <workbook.xlsx> --validate-only
```
Exit 0 means valid. Fix every `errors` entry and review the `warnings`. The checks:
- required fields, unique SKUs, no `EXAMPLE-` rows
- every SKU has ≥1 selling model option and ≤1 default
- selling models exist and are Active, with a matching type
- currencies are active
- every SKU/model has a Standard entry, and every custom-book entry has a Standard entry for the same SKU/model/currency
- bundle parents are `Bundle`, and children exist and are priced in every book their bundle is in
- category codes are unique and none is its own parent

### Step 5: Load
```bash
python3 rca_loader.py {{TARGET_ORG_ALIAS}} <workbook.xlsx> --conflict {{skip|update|abort}}
```
Load order (all lookups by name/code, never by source Id):
1. `Product2`, matched on `StockKeepingUnit`
   - Simple → `Type` blank, `ConfigureDuringSale` blank
   - Bundle → `Type=Bundle`, `ConfigureDuringSale=NotAllowed`
2. `ProductSellingModel`: missing models are created as Active
3. `ProductSellingModelOption`: term/evergreen options get the org's proration policy
4. `Pricebook2`: new custom books
5. `PricebookEntry`: Standard first, then custom
6. `ProductRelatedComponent`, static rules:
   - relationship type `Bundle`→`BundleComponent`
   - `IsDefaultComponent=true`, `IsComponentRequired=true`, `IsQuantityEditable=false`
   - no parent/child selling model, no `QuantityScaleMethod`
7. `ProductCatalog` → `ProductCategory` (parents first) → `ProductCategoryProduct`

After the load, the loader also:
- refreshes the decision tables (full): `Price_Book_Entry_Decision_Table_v2`, `Bundle_Based_Adjustment_Decision_Table`, `Derived_Pricing_Entries_Decision_Table`
- starts a FULL search index rebuild

Re-running is safe: existing rows are detected and skipped (or updated with `--conflict update`).

Refresh request bodies, if run by hand:
```json
POST /services/data/v66.0/actions/standard/refreshDecisionTable
{"inputs":[{"decisionTableApiName":"Price_Book_Entry_Decision_Table_v2","isDecisionTableIncremental":false}]}

POST /services/data/v66.0/connect/pcm/index/deploy
{"snapshot":{"activationType":"IMMEDIATE"},"buildType":"FULL"}
```

### Step 6: Verify active, priced, discoverable, quotable
Simple products and bundle roots, per price book and currency:
```bash
python3 verify.py {{TARGET_ORG_ALIAS}} {{SKU,SKU,...}} "Standard Price Book" --currency USD --catalog {{CATALOG_CODE}} --quote
python3 verify.py {{TARGET_ORG_ALIAS}} {{SKU,...}} "{{CUSTOM_BOOK}}" --currency {{CUR}} --account "MMTEST Account {{CUR}}" --quote
```
Static bundles (root + component lines + a `QuoteLineRelationship` per component):
```bash
python3 bundle_quote.py {{TARGET_ORG_ALIAS}} {{BUNDLE_SKU}} "Standard Price Book" USD System
```
The Place Sales Transaction request used by `verify.py` (simple lines):
```json
POST /services/data/v66.0/connect/rev/sales-transaction/actions/place
{"pricingPref":"System","configurationPref":{"configurationMethod":"System"},
 "graph":{"graphId":"mmtestQuote","records":[
  {"referenceId":"refQuote","record":{"attributes":{"type":"Quote","method":"POST"},
    "Name":"MMTEST Quotability Check","QuoteAccountId":"<ACCOUNT_ID>","CurrencyIsoCode":"USD","Pricebook2Id":"<PRICEBOOK_ID>"}},
  {"referenceId":"refLine1","record":{"attributes":{"type":"QuoteLineItem","method":"POST"},
    "QuoteId":"@{refQuote.id}","Product2Id":"<PRODUCT_ID>","PricebookEntryId":"<PBE_ID>","Quantity":1,"StartDate":"<YYYY-MM-DD>",
    "PeriodBoundary":"Anniversary","BillingFrequency":"Annual","SubscriptionTerm":1}}]}}
```
Line fields by selling model:
- **One-Time lines**: omit `PeriodBoundary`, `BillingFrequency` and `SubscriptionTerm`
- **Evergreen lines**: `PeriodBoundary` + `BillingFrequency`
- **Term-Defined lines**: also `SubscriptionTerm`, counted in the model's pricing-term unit (1 = one year on Term Annual)

Bundle component records added by `bundle_quote.py`, one pair per component:
```json
{"referenceId":"c0","record":{"attributes":{"type":"QuoteLineItem","method":"POST"},"QuoteId":"@{q.id}",
  "Product2Id":"<CHILD_ID>","PricebookEntryId":"<CHILD_PBE_ID>","Quantity":<COMPONENT_QTY>,"StartDate":"<DATE>"}},
{"referenceId":"r0","record":{"attributes":{"type":"QuoteLineRelationship","method":"POST"},
  "MainQuoteLineId":"@{root.id}","AssociatedQuoteLineId":"@{c0.id}","ProductRelatedComponentId":"<PRC_ID>",
  "ProductRelationshipTypeId":"<REL_TYPE_ID>","AssociatedQuoteLinePricing":"NotIncludedInBundlePrice",
  "AssociatedQuantScaleMethod":"Proportional"}}
```

### Step 7: Clean up (ask) and report
- Ask whether to keep or delete the test quotes and `MMTEST Account*` accounts. Delete quotes first, then accounts.
- If example `MMTEST-` products were loaded only for testing, delete them in this order:
  1. `ProductCategoryProduct`
  2. `ProductRelatedComponent`
  3. `PricebookEntry` (custom books, then Standard)
  4. `ProductSellingModelOption`
  5. `Product2`
  6. `ProductCategory` (children first)
  7. `ProductCatalog`
  8. the custom `Pricebook2`

  Products that have quote lines on undeleted quotes can't be deleted; deactivate them instead.
  Use one anonymous Apex run, scoped to the loaded SKUs, catalog codes and book names. The REST collection DELETE (`composite/sobjects?ids=`) is rejected by the authenticated request command, so don't use it:
  ```apex
  Set<String> skus = new Set<String>{'MMTEST-SW-SUB','MMTEST-HW-DEV','MMTEST-SVC-SETUP','MMTEST-BDL-KIT','R-100','REMOTE-MON-STRT','BEM-0003KWH','PW-0009KWH','BATSYS-00001'};
  Set<String> catCodes = new Set<String>{'CAT-MMTEST','CAT-CIRRUS-SOLAR-SOLUTIONS-CATALOG'};
  Set<String> books = new Set<String>{'MMTEST Price Book','MMTEST Cirrus Price Book'};
  Set<Id> prod = new Map<Id, Product2>([SELECT Id FROM Product2 WHERE StockKeepingUnit IN :skus]).keySet();
  Set<Id> cats = new Map<Id, ProductCatalog>([SELECT Id FROM ProductCatalog WHERE Code IN :catCodes]).keySet();
  delete [SELECT Id FROM Quote WHERE Name LIKE 'MMTEST%'];
  delete [SELECT Id FROM Account WHERE Name LIKE 'MMTEST Account%'];
  delete [SELECT Id FROM ProductCategoryProduct WHERE ProductId IN :prod];
  delete [SELECT Id FROM ProductRelatedComponent WHERE ParentProductId IN :prod OR ChildProductId IN :prod];
  delete [SELECT Id FROM PricebookEntry WHERE Product2Id IN :prod AND Pricebook2.IsStandard = false];
  delete [SELECT Id FROM PricebookEntry WHERE Product2Id IN :prod AND Pricebook2.IsStandard = true];
  delete [SELECT Id FROM ProductSellingModelOption WHERE Product2Id IN :prod];
  delete [SELECT Id FROM Product2 WHERE Id IN :prod];
  delete [SELECT Id FROM ProductCategory WHERE CatalogId IN :cats AND ParentCategoryId != null];
  delete [SELECT Id FROM ProductCategory WHERE CatalogId IN :cats];
  delete [SELECT Id FROM ProductCatalog WHERE Id IN :cats];
  delete [SELECT Id FROM Pricebook2 WHERE Name IN :books AND IsStandard = false];
  System.debug('CLEANUP DONE');
  ```
  ```bash
  sf apex run --file cleanup.apex --target-org {{TARGET_ORG_ALIAS}}
  ```
  Re-run the Step 6 queries afterwards to confirm 0 rows remain.
- Give the user a summary:
  - counts created / skipped / updated
  - the conversion report (org path)
  - test quote ids and totals
  - remaining warnings (families, skipped price entries)

## Verification
- `SELECT StockKeepingUnit, IsActive, Type, ConfigureDuringSale FROM Product2 WHERE StockKeepingUnit IN (...)`: all `IsActive=true`. Bundles show `Type=Bundle`, `ConfigureDuringSale=NotAllowed`
- `SELECT Product2.StockKeepingUnit, ProductSellingModel.Name, IsDefault FROM ProductSellingModelOption WHERE Product2.StockKeepingUnit IN (...)`: ≥1 per SKU, ≤1 default
- `SELECT Product2.StockKeepingUnit, Pricebook2.Name, ProductSellingModel.Name, CurrencyIsoCode, UnitPrice FROM PricebookEntry WHERE IsActive=true AND Product2.StockKeepingUnit IN (...)`: the full SKU × model × currency × book matrix
- `POST /connect/cpq/products {"catalogId":"<ID>"}` returns the placed SKUs under `result[]` with their prices and `qualificationContext.isQualified=true`
- The Place response has `isSuccess=true`
- `SELECT Product2.StockKeepingUnit, ListPrice, TotalPrice FROM QuoteLineItem WHERE QuoteId='<id>'`: ListPrice equals the PBE UnitPrice on every line
- Bundle quotes show one `QuoteLineRelationship` per component, and the quote total equals the sum of the component lines

**Measured results from the original run** (QuantumBit RCA target org, 7 currencies; SDO source org, USD only):

| Test | Result |
|---|---|
| Excel load: 4 products | 5 PSMOs, 1 new book, 70 PBEs, 2 components, catalog + category + 4 placements; 0 errors |
| Simple quote, Standard/USD | 5 lines at list ($1,200 Term Annual for 1 yr, $110, $500, $250) |
| Simple quote, custom/EUR | €1,051.64 / €96.40 / €438.18 / €219.09 |
| Static bundle, USD | $1,250 (2 × $500 + $250), 2 relationships |
| Static bundle, custom/EUR | €1,095.45 |
| Org copy: 4 selected + 1 auto-added child | 7 PSMOs, 70 PBEs, configurable→static conversion, 3 categories; 0 errors |
| Copied products quote, Standard/USD | all 7 lines at list. R-100 priced on One-Time/Evergreen Monthly/Evergreen Annual (remapped) |
| Converted bundle quote | Battery System → 9 KWH Power Wall, $6,600 |
| Copied custom book, GBP | £598.18 / £18.69 / £186.93 |

## Troubleshooting

### Issue: Place fails with "You do not have the access on field QuoteLineItem : ProductSellingModelId"
**Cause:** `QuoteLineItem.ProductSellingModelId` is not createable. The system sets it from the price book entry.
**Fix:** Omit it. Send `PricebookEntryId` (whose entry carries the selling model) and `Product2Id`.

### Issue: Place fails with INVALID_PERIOD_BOUNDARY
**Cause:** Term-defined and evergreen lines need a proration start setting.
**Fix:** Set `"PeriodBoundary":"Anniversary"` (or AlignToCalendar / DayOfPeriod / LastDayOfPeriod) on subscription lines.

### Issue: Place fails with "When the SellingModelType is Evergreen or Term-Defined, BillingFrequency can't be null"
**Cause:** Billing is enabled in the org.
**Fix:** Set `BillingFrequency` on subscription lines. Valid values: Monthly, Quarterly, Semi-Annual, Annual, Weekly, MilestonePlan. Derive it from the model's PricingTermUnit (Annual→Annual, Months→Monthly).

### Issue: A Term Annual line totals 12× the list price
**Cause:** `SubscriptionTerm` is counted in the selling model's pricing-term unit, not in months.
**Fix:** Use `SubscriptionTerm: 1` for one year on Term Annual, or 12 for a year on Term Monthly.

### Issue: The static bundle root quotes at $0 with no components
**Cause:** Place does not expand static bundle components from the catalog, whatever `configurationMethod` is set to (System / Force / Skip all tested).
**Fix:** Send the component lines plus one `QuoteLineRelationship` per component in the same graph (see `bundle_quote.py`).

### Issue: The search index rebuild returns PCM_RUNTIME_SNAPSHOT_DEPLOY_001 "Request parameters missing"
**Fix:** The body must be `{"snapshot":{"activationType":"IMMEDIATE"},"buildType":"FULL"}`. The build is asynchronous.

### Issue: `/connect/cpq/products` returns JSON_PARSER_ERROR "Unrecognized field pricebookId"
**Fix:** Send only `catalogId` (plus optional `categoryId`, `fields`, `pageSize`, `pageToken`). Products are returned under `result[]`, not `products[]`.

### Issue: A REST call returns 401 INVALID_AUTH_HEADER when reusing a raw access token
**Fix:** Route REST calls through the connected org's authenticated request command (`sf api request rest … -i`), as `rca_loader.Org.rest` does.

### Issue: Cleanup DELETE fails with "No 'mode' found in 'body' entry"
**Cause:** The authenticated request command doesn't support DELETE on `composite/sobjects?ids=…`.
**Fix:** Delete with the anonymous Apex in Step 7.

### Issue: Place says "Could not find product with ID …" for newly loaded products
**Cause:** A stale decision table or search index (rlm-base-dev measured fact).
**Fix:** Re-run the refresh, wait a few minutes for the index build, then retry Place.

### Issue: A price is 0 or unchanged on a quote line
**Cause:** No PBE for the product × book × selling model × currency, or the table is stale.
**Fix:** Query the PBE and refresh `Price_Book_Entry_Decision_Table_v2`.

### Issue: Source price entries are skipped as "no selling model"
**Cause:** Legacy Sales Cloud price entries without a `ProductSellingModelId` can't be quoted in RCA.
**Fix:** Expected. If a product has *only* such entries, it gets the default selling model and its prices are not copied: add them in the workbook before loading.

### Issue: Family value warning
**Cause:** The picklist is unrestricted, so the value is stored, but it is hidden in the UI.
**Fix:** See Step 3.

### Platform rules that cause failures if ignored
- `Product2.Type` can't be changed after creation; a wrong choice means a new product.
- A PBE's `ProductSellingModelId` can't be changed; create a new entry.
- `ProductSellingModelOption.ProrationPolicyId` is create-only.
- A selling model can't return to Draft once Active.
- Static bundle components must be `IsDefaultComponent=true`. If one parent/child selling model is set, both must be. Configurable bundles reject component selling models and need component groups (out of scope here).
- A product with `IsSoldOnlyWithOtherProds=true` can't be assigned to a category.
- Category codes must be unique across all levels and catalogs. A collision makes a category its own parent.
- Every bundle child must be priced in each price book its bundle is quoted from.

## Notes
- The org-copy path never reuses source Ids. Selling models are matched on type + pricing term + unit first (e.g. source `Monthly` → target `Evergreen Monthly`), then on name. Price books match on name. Currencies use ISO code with the target's exchange rates.
- For a large selection the loader batches 200 records per request. For thousands of rows, consider the repo's SFDMU plan approach (`datasets/sfdmu/qb/en-US/qb-pcm` and `qb-pricing`).
- `Product2.SelectedProductSellingModelId` was not present in the measured target org, so it is not used as a PCM-enabled gate. Check for `ProductSellingModel`/`ProductSellingModelOption` instead.
- Test records use the `MMTEST` prefix and `MMTEST Account <CUR>` accounts so they are easy to find and remove.

## Scripts
These are the same scripts shipped as `<name>.py.txt` files. If a file is missing, create it in the working folder exactly as shown.

### `build_template.py` — Workbook builder (used by gen_template.py and org_copy.py)
```python
"""Build the RCA product catalog Excel template (and optionally a filled test workbook)."""
import sys
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.utils import get_column_letter

REQ = PatternFill("solid", fgColor="0176D3")
OPT = PatternFill("solid", fgColor="5C5C5C")
WHITE = Font(bold=True, color="FFFFFF")

SHEETS = {
    "Products": [
        ("StockKeepingUnit", True, "Unique product key. Used to upsert and to link all other sheets."),
        ("Name", True, "Product name shown in quotes."),
        ("ProductCode", True, "Product code (often = SKU)."),
        ("Type", True, "Simple or Bundle. CANNOT be changed after creation. Bundles are loaded as static (fixed) bundles."),
        ("Description", False, ""),
        ("Family", False, "Must be a value in the org's Product Family picklist (see Lists)."),
        ("IsActive", True, "TRUE to make the product sellable."),
        ("IsAssetizable", True, "TRUE if the sale should create an asset (renew/amend/cancel). On a bundle, applies to all children."),
        ("QuantityUnitOfMeasure", False, "e.g. Each"),
        ("DisplayUrl", False, "Image URL"),
        ("AvailabilityDate", False, "YYYY-MM-DD (informational)"),
    ],
    "SellingModelOptions": [
        ("StockKeepingUnit", True, "Product SKU from Products sheet."),
        ("SellingModelName", True, "Name of an Active Product Selling Model in the target org (see Lists)."),
        ("SellingModelType", True, "OneTime, TermDefined or Evergreen."),
        ("IsDefault", True, "TRUE on at most one row per SKU."),
    ],
    "PriceBookEntries": [
        ("StockKeepingUnit", True, "Product SKU."),
        ("SellingModelName", True, "Must match a SellingModelOptions row for this SKU."),
        ("PriceBookName", True, "'Standard Price Book' or a custom book name. A Standard row is required for every SKU/model/currency used in a custom book."),
        ("CurrencyIsoCode", True, "Active currency ISO code (multi-currency orgs). Use the corporate currency in single-currency orgs."),
        ("UnitPrice", True, "List price per pricing term unit (e.g. per year for Term Annual)."),
        ("IsActive", True, "TRUE"),
    ],
    "BundleComponents": [
        ("ParentSKU", True, "SKU of a product with Type = Bundle."),
        ("ChildSKU", True, "SKU of a Simple product (must also be priced in the same price book)."),
        ("Quantity", True, "Whole number >= 1."),
        ("Sequence", False, "Display order."),
        ("DoesBundlePriceIncludeChild", False, "TRUE if the bundle price already includes this child (child priced at 0)."),
    ],
    "CatalogPlacement": [
        ("StockKeepingUnit", True, "Product SKU."),
        ("CatalogCode", True, "Existing or new catalog code."),
        ("CatalogName", False, "Required when the catalog is new."),
        ("CategoryCode", True, "Unique across ALL levels and catalogs."),
        ("CategoryName", False, "Required when the category is new."),
        ("ParentCategoryCode", False, "Blank for a top-level category. Must not equal CategoryCode."),
        ("IsPrimaryCategory", False, "TRUE/FALSE"),
    ],
}

INSTRUCTIONS = [
    "Revenue Cloud Advanced - Product Catalog Load Template",
    "",
    "Blue headers = required, grey headers = optional. Delete the EXAMPLE- rows before uploading.",
    "Sheets are loaded in this order: Products > SellingModelOptions > PriceBookEntries > BundleComponents > CatalogPlacement.",
    "",
    "Rules",
    "1. StockKeepingUnit is the key that links every sheet. It must be unique.",
    "2. Type cannot be changed after a product is created. Choose Simple or Bundle carefully.",
    "3. Every product needs at least one SellingModelOptions row and one Standard Price Book entry per selling model (and per currency) to be quotable.",
    "4. A PriceBookEntries row's selling model cannot be changed after load - delete and re-create instead.",
    "5. Bundles are static (fixed kits): every child is always included at the given Quantity; buyers cannot change it.",
    "6. Every bundle child must be priced in the same price book(s) as its bundle.",
    "7. CatalogPlacement is optional. Category codes must be unique across levels and catalogs.",
    "8. Family values must exist in the target org's Product Family picklist (add them first if not).",
    "9. Products marked 'sold only with other products' cannot be placed in a category.",
    "",
    "Valid values for dropdowns are on the Lists sheet (refreshed from the target org when the template is generated).",
]


def build(path, lists, rows=None):
    wb = Workbook()
    ins = wb.active
    ins.title = "Instructions"
    for i, line in enumerate(INSTRUCTIONS, 1):
        c = ins.cell(row=i, column=1, value=line)
        if i == 1:
            c.font = Font(bold=True, size=14)
        elif line in ("Rules",):
            c.font = Font(bold=True)
    ins.column_dimensions["A"].width = 130

    lst = wb.create_sheet("Lists")
    list_cols = {}
    for ci, (name, vals) in enumerate(lists.items(), 1):
        lst.cell(row=1, column=ci, value=name).font = Font(bold=True)
        for ri, v in enumerate(vals, 2):
            lst.cell(row=ri, column=ci, value=v)
        col = get_column_letter(ci)
        list_cols[name] = f"Lists!${col}$2:${col}${max(2, len(vals) + 1)}"
        lst.column_dimensions[col].width = 28

    validations = {
        "Type": "Types", "Family": "Families", "SellingModelName": "SellingModels",
        "SellingModelType": "SellingModelTypes", "CurrencyIsoCode": "Currencies",
        "PriceBookName": "PriceBooks", "IsActive": "Booleans", "IsAssetizable": "Booleans",
        "IsDefault": "Booleans", "DoesBundlePriceIncludeChild": "Booleans", "IsPrimaryCategory": "Booleans",
        "QuantityUnitOfMeasure": "UnitsOfMeasure",
    }
    for sheet, cols in SHEETS.items():
        ws = wb.create_sheet(sheet)
        for ci, (name, req, note) in enumerate(cols, 1):
            c = ws.cell(row=1, column=ci, value=name)
            c.fill = REQ if req else OPT
            c.font = WHITE
            c.alignment = Alignment(horizontal="center")
            n = ws.cell(row=2, column=ci, value=note)
            n.font = Font(italic=True, color="5C5C5C", size=9)
            n.alignment = Alignment(wrap_text=True, vertical="top")
            ws.column_dimensions[get_column_letter(ci)].width = max(18, len(name) + 4)
            key = validations.get(name)
            if key and key in list_cols:
                dv = DataValidation(type="list", formula1=list_cols[key], allow_blank=not req)
                if key == "PriceBooks":
                    dv.showErrorMessage = False  # allow new custom book names
                ws.add_data_validation(dv)
                dv.add(f"{get_column_letter(ci)}3:{get_column_letter(ci)}2000")
        ws.row_dimensions[2].height = 60
        ws.freeze_panes = "A3"
        for r in (rows or {}).get(sheet, []):
            ws.append([r.get(name) for name, _, _ in cols])
    lst.sheet_state = "hidden"
    wb.move_sheet("Lists", offset=len(wb.sheetnames))
    wb.save(path)


if __name__ == "__main__":
    import json
    cfg = json.load(open(sys.argv[1]))
    build(cfg["out"], cfg["lists"], cfg.get("rows"))
    print("wrote", cfg["out"])
```

### `gen_template.py` — Regenerate the upload template with the target org's dropdown values
```python
"""Regenerate rca-product-catalog-template.xlsx with dropdown values from the target org.

usage: python3 gen_template.py <target_alias> [out.xlsx]
"""
import json, subprocess, sys
sys.path.insert(0, ".")
from build_template import build

ORG = sys.argv[1]


def q(soql):
    out = subprocess.run(["sf", "data", "query", "--target-org", ORG, "-q", soql, "--json"],
                         capture_output=True, text=True).stdout
    return json.loads(out)["result"]["records"]


def picklist(field):
    out = subprocess.run(["sf", "sobject", "describe", "--sobject", "Product2", "--target-org", ORG, "--json"],
                         capture_output=True, text=True).stdout
    f = {x["name"]: x for x in json.loads(out)["result"]["fields"]}
    return [p["value"] for p in f[field]["picklistValues"] if p["active"]]


models = q("SELECT Name, SellingModelType FROM ProductSellingModel WHERE Status='Active' ORDER BY Name")
curr = q("SELECT IsoCode, ConversionRate, DecimalPlaces, IsCorporate FROM CurrencyType WHERE IsActive=true")
books = q("SELECT Name FROM Pricebook2 WHERE IsActive=true ORDER BY IsStandard DESC, Name")
lists = {
    "Types": ["Simple", "Bundle"],
    "Families": picklist("Family"),
    "SellingModels": [m["Name"] for m in models],
    "SellingModelTypes": ["OneTime", "TermDefined", "Evergreen"],
    "Currencies": [c["IsoCode"] for c in curr],
    "PriceBooks": [b["Name"] for b in books],
    "Booleans": ["TRUE", "FALSE"],
    "UnitsOfMeasure": picklist("QuantityUnitOfMeasure"),
}
corp = next(c for c in curr if c["IsCorporate"])["IsoCode"]


def prices(sku, model, usd, books_):
    rows = []
    for b in books_:
        for c in curr:
            rate = c["ConversionRate"]
            rows.append({"StockKeepingUnit": sku, "SellingModelName": model, "PriceBookName": b,
                         "CurrencyIsoCode": c["IsoCode"],
                         "UnitPrice": round(usd * rate, int(c["DecimalPlaces"])), "IsActive": "TRUE"})
    return rows


def P(sku, name, typ, fam, desc, assetizable="TRUE"):
    return {"StockKeepingUnit": sku, "Name": name, "ProductCode": sku, "Type": typ, "Family": fam,
            "Description": desc, "IsActive": "TRUE", "IsAssetizable": assetizable,
            "QuantityUnitOfMeasure": "Each"}


# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
ex = {
    "Products": [P("EXAMPLE-SUB", "Example Subscription", "Simple", "Software", "Delete me"),
                 P("EXAMPLE-HW", "Example Device", "Simple", "Hardware", "Delete me"),
                 P("EXAMPLE-KIT", "Example Kit", "Bundle", "Bundle", "Delete me")],
    "SellingModelOptions": [
        {"StockKeepingUnit": "EXAMPLE-SUB", "SellingModelName": "Term Annual", "SellingModelType": "TermDefined", "IsDefault": "TRUE"},
        {"StockKeepingUnit": "EXAMPLE-HW", "SellingModelName": "One-Time", "SellingModelType": "OneTime", "IsDefault": "TRUE"},
        {"StockKeepingUnit": "EXAMPLE-KIT", "SellingModelName": "One-Time", "SellingModelType": "OneTime", "IsDefault": "TRUE"}],
    "PriceBookEntries": [
        {"StockKeepingUnit": "EXAMPLE-SUB", "SellingModelName": "Term Annual", "PriceBookName": "Standard Price Book", "CurrencyIsoCode": corp, "UnitPrice": 1200, "IsActive": "TRUE"},
        {"StockKeepingUnit": "EXAMPLE-HW", "SellingModelName": "One-Time", "PriceBookName": "Standard Price Book", "CurrencyIsoCode": corp, "UnitPrice": 500, "IsActive": "TRUE"},
        {"StockKeepingUnit": "EXAMPLE-KIT", "SellingModelName": "One-Time", "PriceBookName": "Standard Price Book", "CurrencyIsoCode": corp, "UnitPrice": 0, "IsActive": "TRUE"}],
    "BundleComponents": [{"ParentSKU": "EXAMPLE-KIT", "ChildSKU": "EXAMPLE-HW", "Quantity": 2, "Sequence": 10, "DoesBundlePriceIncludeChild": "FALSE"}],
    "CatalogPlacement": [{"StockKeepingUnit": "EXAMPLE-SUB", "CatalogCode": "CAT-EXAMPLE", "CatalogName": "Example Catalog",
                          "CategoryCode": "CAT-EXAMPLE-SOFTWARE", "CategoryName": "Software", "ParentCategoryCode": "", "IsPrimaryCategory": "TRUE"}],
}
build(sys.argv[2] if len(sys.argv) > 2 else "rca-product-catalog-template.xlsx", lists, ex)
print("template written")
```

### `rca_loader.py` — Validator + loader + post-load refresh (shared by both paths)
```python
"""Validate and load an RCA product workbook into a target org.

usage: python3 rca_loader.py <org_alias> <workbook.xlsx> [--conflict skip|update|abort] [--validate-only]
"""
import json, subprocess, sys, urllib.request, urllib.parse, urllib.error, argparse
import pandas as pd

API = "v66.0"


class Org:
    """REST calls go through the org's authenticated Salesforce connection (no raw tokens handled)."""

    def __init__(self, alias):
        self.alias = alias

    def rest(self, method, path, body=None):
        import tempfile, os, re
        url = path if path.startswith("/services") else f"/services/data/{API}/{path.lstrip('/')}"
        cmd = ["sf", "api", "request", "rest", url, "--target-org", self.alias, "-X", method, "-i",
               "-H", "Content-Type:application/json"]
        tmp = None
        if body is not None:
            tmp = tempfile.NamedTemporaryFile("w", suffix=".json", delete=False)
            json.dump(body, tmp); tmp.close()
            cmd += ["-b", "@" + tmp.name]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if tmp:
            os.unlink(tmp.name)
        out = p.stdout
        m = re.search(r"HTTP/[\d.]+ (\d{3})", out)
        code = int(m.group(1)) if m else 0
        bodytxt = out.split("\n\n", 1)[1].strip() if "\n\n" in out else out.strip()
        j = bodytxt.find("{"); k = bodytxt.find("[")
        starts = [x for x in (j, k) if x >= 0]
        bodytxt = bodytxt[min(starts):] if starts else ""
        if not (200 <= code < 300):
            raise RuntimeError(f"{method} {url} -> {code}: {(bodytxt or p.stderr)[:2000]}")
        return json.loads(bodytxt) if bodytxt else {}

    def query(self, soql):
        res = self.rest("GET", "query?q=" + urllib.parse.quote(soql))
        recs = res["records"]
        while not res["done"]:
            res = self.rest("GET", res["nextRecordsUrl"]); recs += res["records"]
        return recs

    def create(self, sobj, rows):
        """Insert rows (allOrNone=false). Returns list of (row, id or None, errors)."""
        out = []
        for i in range(0, len(rows), 200):
            chunk = rows[i:i + 200]
            res = self.rest("POST", "composite/sobjects", {"allOrNone": False, "records": [
                dict(r, attributes={"type": sobj}) for r in chunk]})
            out += [(r, x.get("id") if x["success"] else None, x.get("errors")) for r, x in zip(chunk, res)]
        return out

    def update(self, sobj, rows):
        out = []
        for i in range(0, len(rows), 200):
            chunk = rows[i:i + 200]
            res = self.rest("PATCH", "composite/sobjects", {"allOrNone": False, "records": [
                dict(r, attributes={"type": sobj}) for r in chunk]})
            out += [(r, x.get("id") if x["success"] else None, x.get("errors")) for r, x in zip(chunk, res)]
        return out


def ids_in(vals):
    return ",".join("'" + str(v).replace("'", "\\'") + "'" for v in vals) or "''"


def b(v, default=False):
    if v is None or (isinstance(v, float) and pd.isna(v)) or v == "":
        return default
    return str(v).strip().upper() in ("TRUE", "1", "YES", "Y")


def s(v):
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return None
    v = str(v).strip()
    return v or None


def read_wb(path):
    sheets = {}
    for name in ["Products", "SellingModelOptions", "PriceBookEntries", "BundleComponents", "CatalogPlacement"]:
        try:
            df = pd.read_excel(path, sheet_name=name, skiprows=[1], dtype=object)
        except ValueError:
            df = pd.DataFrame()
        df = df.dropna(how="all")
        sheets[name] = [{k: (None if (isinstance(v, float) and pd.isna(v)) else v) for k, v in r.items()}
                        for r in df.to_dict("records")]
    return sheets


# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
def validate(org, wb):
    errs, warns = [], []
    P, M, E, C, K = (wb[k] for k in ["Products", "SellingModelOptions", "PriceBookEntries", "BundleComponents", "CatalogPlacement"])
    skus = [s(p.get("StockKeepingUnit")) for p in P]
    for i, p in enumerate(P, 3):
        for f in ["StockKeepingUnit", "Name", "ProductCode", "Type"]:
            if not s(p.get(f)):
                errs.append(f"Products row {i}: {f} is required")
        if s(p.get("Type")) and s(p.get("Type")) not in ("Simple", "Bundle"):
            errs.append(f"Products row {i}: Type must be Simple or Bundle")
        if str(p.get("StockKeepingUnit", "")).startswith("EXAMPLE-"):
            errs.append(f"Products row {i}: delete EXAMPLE- rows before loading")
    dup = {x for x in skus if x and skus.count(x) > 1}
    if dup:
        errs.append(f"Products: duplicate SKUs {sorted(dup)}")
    skuset = set(skus)
    types = {s(p["StockKeepingUnit"]): s(p.get("Type")) for p in P}

    models = {m["Name"]: m for m in org.query("SELECT Id, Name, SellingModelType, Status FROM ProductSellingModel")}
    fam = org.rest("GET", "sobjects/Product2/describe")
    fams = {p["value"] for f in fam["fields"] if f["name"] == "Family" for p in f["picklistValues"] if p["active"]}
    for i, p in enumerate(P, 3):
        if s(p.get("Family")) and s(p.get("Family")) not in fams:
            warns.append(f"Products row {i}: Family '{p['Family']}' is not in the org picklist (stored, but hidden in the UI). Add it to the Product Family picklist or map it.")

    defaults, psmo = {}, set()
    for i, m in enumerate(M, 3):
        k = s(m.get("StockKeepingUnit"))
        if k not in skuset:
            errs.append(f"SellingModelOptions row {i}: SKU {k} not in Products")
        name = s(m.get("SellingModelName"))
        if name not in models:
            warns.append(f"SellingModelOptions row {i}: selling model '{name}' not in org - will be created ({m.get('SellingModelType')})")
        elif models[name]["Status"] != "Active":
            errs.append(f"SellingModelOptions row {i}: selling model '{name}' is {models[name]['Status']}, must be Active")
        elif s(m.get("SellingModelType")) and models[name]["SellingModelType"] != s(m.get("SellingModelType")):
            errs.append(f"SellingModelOptions row {i}: '{name}' is {models[name]['SellingModelType']} in org, sheet says {m.get('SellingModelType')}")
        if b(m.get("IsDefault")):
            defaults[k] = defaults.get(k, 0) + 1
        psmo.add((k, name))
    for k, n in defaults.items():
        if n > 1:
            errs.append(f"SellingModelOptions: {k} has {n} IsDefault rows (max 1)")
    for k in skuset:
        if not any(x[0] == k for x in psmo):
            errs.append(f"{k}: no SellingModelOptions row - product would not be quotable")

    curr = {c["IsoCode"] for c in org.query("SELECT IsoCode FROM CurrencyType WHERE IsActive=true")} \
        if "CurrencyType" in [x["name"] for x in org.rest("GET", "sobjects")["sobjects"]] else None
    std = {}
    priced = set()
    for i, e in enumerate(E, 3):
        k, name, book, cur = s(e.get("StockKeepingUnit")), s(e.get("SellingModelName")), s(e.get("PriceBookName")), s(e.get("CurrencyIsoCode"))
        if (k, name) not in psmo:
            errs.append(f"PriceBookEntries row {i}: {k}/{name} has no SellingModelOptions row")
        if e.get("UnitPrice") is None:
            errs.append(f"PriceBookEntries row {i}: UnitPrice required")
        if curr is not None and cur not in curr:
            errs.append(f"PriceBookEntries row {i}: currency {cur} not active in org")
        if book == "Standard Price Book":
            std[(k, name, cur)] = True
        priced.add((k, book))
    for i, e in enumerate(E, 3):
        k, name, book, cur = s(e.get("StockKeepingUnit")), s(e.get("SellingModelName")), s(e.get("PriceBookName")), s(e.get("CurrencyIsoCode"))
        if book != "Standard Price Book" and (k, name, cur) not in std:
            errs.append(f"PriceBookEntries row {i}: custom-book entry needs a Standard Price Book entry for {k}/{name}/{cur}")
    for k, name in psmo:
        if (k, name, ) and not any(x[0] == k and x[1] == name for x in std):
            errs.append(f"{k}/{name}: no Standard Price Book entry")

    for i, c in enumerate(C, 3):
        par, ch = s(c.get("ParentSKU")), s(c.get("ChildSKU"))
        if types.get(par) != "Bundle":
            errs.append(f"BundleComponents row {i}: parent {par} is not a Bundle in Products")
        if ch not in skuset:
            errs.append(f"BundleComponents row {i}: child {ch} not in Products")
        elif types.get(ch) == "Bundle":
            warns.append(f"BundleComponents row {i}: child {ch} is a bundle (nested bundle)")
        try:
            if int(c.get("Quantity")) < 1:
                raise ValueError
        except Exception:
            errs.append(f"BundleComponents row {i}: Quantity must be a whole number >= 1")
        for (pk, book) in [x for x in priced if x[0] == par]:
            if (ch, book) not in priced:
                errs.append(f"BundleComponents row {i}: child {ch} is not priced in '{book}' like its bundle")

    codes = {}
    for i, k in enumerate(K, 3):
        code, parent = s(k.get("CategoryCode")), s(k.get("ParentCategoryCode"))
        if code and parent and code == parent:
            errs.append(f"CatalogPlacement row {i}: category {code} cannot be its own parent")
        if code:
            prev = codes.setdefault(code, (s(k.get("CatalogCode")), parent))
            if prev != (s(k.get("CatalogCode")), parent):
                errs.append(f"CatalogPlacement row {i}: category code {code} reused with a different catalog/parent - codes must be unique across levels and catalogs")
        if s(k.get("StockKeepingUnit")) not in skuset:
            errs.append(f"CatalogPlacement row {i}: SKU not in Products")
    return errs, warns


# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
def load(org, wb, conflict="skip"):
    log = {"created": {}, "updated": {}, "skipped": [], "errors": []}

    def rec(kind, sobj, res):
        for r, i, e in res:
            if i:
                log[kind].setdefault(sobj, []).append(i)
            else:
                log["errors"].append({"object": sobj, "row": r, "errors": e})

    P, M, E, C, K = (wb[k] for k in ["Products", "SellingModelOptions", "PriceBookEntries", "BundleComponents", "CatalogPlacement"])
    skus = [s(p["StockKeepingUnit"]) for p in P]
    existing = {r["StockKeepingUnit"]: r for r in org.query(
        f"SELECT Id, StockKeepingUnit, Type FROM Product2 WHERE StockKeepingUnit IN ({ids_in(skus)})")}
    if existing and conflict == "abort":
        raise SystemExit(f"ABORT: SKUs already exist: {sorted(existing)}")

    # 1. Product2
    ins, upd = [], []
    for p in P:
        k = s(p["StockKeepingUnit"])
        row = {"Name": s(p["Name"]), "ProductCode": s(p["ProductCode"]), "StockKeepingUnit": k,
               "Description": s(p.get("Description")), "Family": s(p.get("Family")),
               "IsActive": b(p.get("IsActive"), True), "IsAssetizable": b(p.get("IsAssetizable"), True),
               "QuantityUnitOfMeasure": s(p.get("QuantityUnitOfMeasure")), "DisplayUrl": s(p.get("DisplayUrl"))}
        if s(p.get("AvailabilityDate")):
            row["AvailabilityDate"] = str(p["AvailabilityDate"])[:10]
        row = {a: v for a, v in row.items() if v is not None}
        if k in existing:
            if conflict == "update":
                upd.append(dict(row, Id=existing[k]["Id"]))
            else:
                log["skipped"].append(k)
            continue
        if s(p["Type"]) == "Bundle":
            row.update(Type="Bundle", ConfigureDuringSale="NotAllowed")
        ins.append(row)
    rec("created", "Product2", org.create("Product2", ins))
    rec("updated", "Product2", org.update("Product2", upd))
    prod = {r["StockKeepingUnit"]: r["Id"] for r in org.query(
        f"SELECT Id, StockKeepingUnit FROM Product2 WHERE StockKeepingUnit IN ({ids_in(skus)})")}
    skip = set(log["skipped"])

    # 2. selling models (create missing) + PSMO
    models = {m["Name"]: m for m in org.query("SELECT Id, Name, SellingModelType FROM ProductSellingModel")}
    new_models = {}
    for m in M:
        n = s(m["SellingModelName"])
        if n not in models and n not in new_models:
            t = s(m["SellingModelType"])
            new_models[n] = {"Name": n, "SellingModelType": t, "Status": "Active"}
            if t != "OneTime":
                new_models[n].update(PricingTerm=1, PricingTermUnit=s(m.get("PricingTermUnit")) or "Months")
    if new_models:
        rec("created", "ProductSellingModel", org.create("ProductSellingModel", list(new_models.values())))
        models = {m["Name"]: m for m in org.query("SELECT Id, Name, SellingModelType FROM ProductSellingModel")}
    pp = org.query("SELECT Id, Name FROM ProrationPolicy ORDER BY CreatedDate LIMIT 1")
    pp = pp[0]["Id"] if pp else None
    have = {(r["Product2Id"], r["ProductSellingModelId"]) for r in org.query(
        f"SELECT Product2Id, ProductSellingModelId FROM ProductSellingModelOption WHERE Product2Id IN ({ids_in(prod.values())})")}
    rows = []
    for m in M:
        k, n = s(m["StockKeepingUnit"]), s(m["SellingModelName"])
        if k in skip or k not in prod:
            continue
        pid, mid = prod[k], models[n]["Id"]
        if (pid, mid) in have:
            continue
        r = {"Product2Id": pid, "ProductSellingModelId": mid, "IsDefault": b(m.get("IsDefault"))}
        if models[n]["SellingModelType"] != "OneTime" and pp:
            r["ProrationPolicyId"] = pp
        rows.append(r)
    rec("created", "ProductSellingModelOption", org.create("ProductSellingModelOption", rows))

    # 3. price books
    books = {r["Name"]: r for r in org.query("SELECT Id, Name, IsStandard FROM Pricebook2")}
    std_id = next(r["Id"] for r in books.values() if r["IsStandard"])
    books["Standard Price Book"] = {"Id": std_id, "IsStandard": True}
    new_books = sorted({s(e["PriceBookName"]) for e in E} - set(books))
    if new_books:
        rec("created", "Pricebook2", org.create("Pricebook2", [{"Name": n, "IsActive": True} for n in new_books]))
        books.update({r["Name"]: r for r in org.query("SELECT Id, Name, IsStandard FROM Pricebook2")})

    # 4. PBEs (standard first)
    multicur = any(s(e.get("CurrencyIsoCode")) for e in E)
    cur_sel = ", CurrencyIsoCode" if multicur else ""
    have = {}
    for r in org.query(f"SELECT Id, Product2Id, Pricebook2Id, ProductSellingModelId{cur_sel} FROM PricebookEntry "
                       f"WHERE Product2Id IN ({ids_in(prod.values())})"):
        have[(r["Product2Id"], r["Pricebook2Id"], r["ProductSellingModelId"], r.get("CurrencyIsoCode"))] = r["Id"]
    for std_pass in (True, False):
        ins, upd = [], []
        for e in E:
            k = s(e["StockKeepingUnit"])
            if k in skip or k not in prod:
                continue
            bk = books[s(e["PriceBookName"])]
            if bool(bk.get("IsStandard")) != std_pass:
                continue
            cur = s(e.get("CurrencyIsoCode")) if multicur else None
            key = (prod[k], bk["Id"], models[s(e["SellingModelName"])]["Id"], cur)
            r = {"UnitPrice": float(e["UnitPrice"]), "IsActive": b(e.get("IsActive"), True)}
            if key in have:
                if conflict == "update":
                    upd.append(dict(r, Id=have[key]))
                continue
            r.update(Product2Id=key[0], Pricebook2Id=key[1], ProductSellingModelId=key[2], UseStandardPrice=False)
            if cur:
                r["CurrencyIsoCode"] = cur
            ins.append(r)
        rec("created", "PricebookEntry", org.create("PricebookEntry", ins))
        rec("updated", "PricebookEntry", org.update("PricebookEntry", upd))

    # 5. static bundle components
    if C:
        rt = org.query("SELECT Id FROM ProductRelationshipType WHERE AssociatedProductRoleCat='BundleComponent' AND MainProductRoleCat='Bundle' LIMIT 1")[0]["Id"]
        have = {(r["ParentProductId"], r["ChildProductId"]) for r in org.query(
            f"SELECT ParentProductId, ChildProductId FROM ProductRelatedComponent WHERE ParentProductId IN ({ids_in(prod.values())})")}
        rows = []
        for c in C:
            par, ch = s(c["ParentSKU"]), s(c["ChildSKU"])
            if par in skip or (prod.get(par), prod.get(ch)) in have:
                continue
            r = {"ParentProductId": prod[par], "ChildProductId": prod[ch], "ProductRelationshipTypeId": rt,
                 "Quantity": int(c["Quantity"]), "IsDefaultComponent": True, "IsComponentRequired": True,
                 "IsQuantityEditable": False, "DoesBundlePriceIncludeChild": b(c.get("DoesBundlePriceIncludeChild"))}
            if c.get("Sequence") is not None:
                r["Sequence"] = int(c["Sequence"])
            rows.append(r)
        rec("created", "ProductRelatedComponent", org.create("ProductRelatedComponent", rows))

    # 6. catalog placement
    if K:
        cats = {r["Code"]: r["Id"] for r in org.query("SELECT Id, Code FROM ProductCatalog WHERE Code != null")}
        new = {}
        for k in K:
            code = s(k["CatalogCode"])
            if code not in cats and code not in new:
                new[code] = {"Name": s(k.get("CatalogName")) or code, "Code": code}
        if new:
            rec("created", "ProductCatalog", org.create("ProductCatalog", list(new.values())))
            cats = {r["Code"]: r["Id"] for r in org.query("SELECT Id, Code FROM ProductCatalog WHERE Code != null")}
        pcs = {r["Code"]: r["Id"] for r in org.query("SELECT Id, Code FROM ProductCategory WHERE Code != null")}
        pending = {}
        for k in K:
            code = s(k["CategoryCode"])
            if code not in pcs:
                pending[code] = k
        while pending:  # parents first
            ready = {c: k for c, k in pending.items() if not s(k.get("ParentCategoryCode")) or s(k["ParentCategoryCode"]) in pcs}
            if not ready:
                log["errors"].append({"object": "ProductCategory", "errors": f"unresolvable parents {list(pending)}"}); break
            rows = []
            for c, k in ready.items():
                r = {"Name": s(k.get("CategoryName")) or c, "Code": c, "CatalogId": cats[s(k["CatalogCode"])]}
                if s(k.get("ParentCategoryCode")):
                    r["ParentCategoryId"] = pcs[s(k["ParentCategoryCode"])]
                rows.append(r)
            rec("created", "ProductCategory", org.create("ProductCategory", rows))
            pcs = {r["Code"]: r["Id"] for r in org.query("SELECT Id, Code FROM ProductCategory WHERE Code != null")}
            for c in ready:
                pending.pop(c)
        have = {(r["ProductCategoryId"], r["ProductId"]) for r in org.query(
            f"SELECT ProductCategoryId, ProductId FROM ProductCategoryProduct WHERE ProductId IN ({ids_in(prod.values())})")}
        rows = []
        for k in K:
            sk = s(k["StockKeepingUnit"])
            key = (pcs.get(s(k["CategoryCode"])), prod.get(sk))
            if sk in skip or key in have or None in key:
                continue
            rows.append({"ProductCategoryId": key[0], "ProductId": key[1], "IsPrimaryCategory": b(k.get("IsPrimaryCategory"))})
        rec("created", "ProductCategoryProduct", org.create("ProductCategoryProduct", rows))
    return log


# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
def refresh(org, tables=("Price_Book_Entry_Decision_Table_v2", "Bundle_Based_Adjustment_Decision_Table",
                         "Derived_Pricing_Entries_Decision_Table")):
    active = {r["DeveloperName"] for r in org.query("SELECT DeveloperName FROM DecisionTable WHERE Status='Active'")}
    out = {}
    for t in tables:
        if t not in active:
            out[t] = "not active - skipped"; continue
        try:
            r = org.rest("POST", "actions/standard/refreshDecisionTable",
                         {"inputs": [{"decisionTableApiName": t, "isDecisionTableIncremental": False}]})
            out[t] = "ok" if r and r[0].get("isSuccess") else r
        except RuntimeError as e:
            out[t] = str(e)
    try:
        out["searchIndex"] = org.rest("POST", "connect/pcm/index/deploy",
                                      {"snapshot": {"activationType": "IMMEDIATE"}, "buildType": "FULL"})
    except RuntimeError as e:
        out["searchIndex"] = str(e)
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("org"); ap.add_argument("workbook")
    ap.add_argument("--conflict", default="skip", choices=["skip", "update", "abort"])
    ap.add_argument("--validate-only", action="store_true")
    ap.add_argument("--no-refresh", action="store_true")
    a = ap.parse_args()
    org = Org(a.org)
    wb = read_wb(a.workbook)
    errs, warns = validate(org, wb)
    print(json.dumps({"errors": errs, "warnings": warns}, indent=1))
    if errs or a.validate_only:
        sys.exit(1 if errs else 0)
    log = load(org, wb, a.conflict)
    print(json.dumps({k: (v if k != "created" else {o: len(i) for o, i in v.items()}) for k, v in log.items()}, indent=1, default=str))
    if not a.no_refresh:
        print(json.dumps(refresh(org), indent=1, default=str))
```

### `org_copy.py` — Org-to-org extractor/transformer → workbook + report
```python
"""Extract products from a SOURCE org and transform them into the RCA workbook shape for the TARGET org.

usage: python3 org_copy.py <source_alias> <target_alias> <out.xlsx> --keys SKU1,SKU2 [options]
  --keys              SKU or ProductCode values (products with no SKU are matched on ProductCode)
  --bundle-mode       convert (configurable -> static, default components only) | skip
  --default-model     selling model for products with no PSMO in source (default One-Time)
  --books             JSON map source book name -> target book name ("Standard Price Book" always maps to Standard).
                      Unmapped non-standard books are skipped and reported.
  --currencies        derive (create every active target currency from target CurrencyType rates) | source (copy as-is)
  --catalogs          comma list of source catalog names to copy placements from (default: none)
"""
import argparse, json, re, sys
sys.path.insert(0, ".")
from rca_loader import Org, ids_in
from build_template import build

ap = argparse.ArgumentParser()
ap.add_argument("source"); ap.add_argument("target"); ap.add_argument("out")
ap.add_argument("--keys", required=True)
ap.add_argument("--bundle-mode", default="convert", choices=["convert", "skip"])
ap.add_argument("--default-model", default="One-Time")
ap.add_argument("--books", default="{}")
ap.add_argument("--currencies", default="derive", choices=["derive", "source"])
ap.add_argument("--catalogs", default="")
a = ap.parse_args()
S, T = Org(a.source), Org(a.target)
book_map = json.loads(a.books)
cat_names = [c.strip() for c in a.catalogs.split(",") if c.strip()]
report = {"converted_bundles": [], "dropped_components": [], "auto_added_children": [], "skipped": [],
          "skipped_pbes": [], "model_remap": {}, "new_models": [], "family_not_in_target": [],
          "key_fallback": [], "conflicts": [], "warnings": []}

FIELDS = "Id, Name, StockKeepingUnit, ProductCode, Type, ConfigureDuringSale, Family, Description, IsActive, IsAssetizable, QuantityUnitOfMeasure, DisplayUrl, IsSoldOnlyWithOtherProds"


def key(p):
    return p["StockKeepingUnit"] or p["ProductCode"]


# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
keys = [k.strip() for k in a.keys.split(",")]
prods = {p["Id"]: p for p in S.query(f"SELECT {FIELDS} FROM Product2 WHERE StockKeepingUnit IN ({ids_in(keys)}) "
                                     f"OR (StockKeepingUnit = null AND ProductCode IN ({ids_in(keys)}))")}
missing = set(keys) - {key(p) for p in prods.values()}
if missing:
    report["warnings"].append(f"not found in source: {sorted(missing)}")

# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
comps = []
for pid, p in list(prods.items()):
    if p["Type"] != "Bundle":
        continue
    rows = S.query(f"SELECT Id, ChildProductId, ChildProductClassificationId, Quantity, IsDefaultComponent, Sequence, "
                   f"DoesBundlePriceIncludeChild, ChildProduct.Name FROM ProductRelatedComponent WHERE ParentProductId = '{pid}' ORDER BY Sequence")
    if p["ConfigureDuringSale"] == "Allowed":
        if a.bundle_mode == "skip":
            report["skipped"].append(f"{key(p)}: configurable bundle (out of scope)"); prods.pop(pid); continue
        report["converted_bundles"].append(key(p))
    for r in rows:
        if r["ChildProductClassificationId"] or not r["IsDefaultComponent"]:
            report["dropped_components"].append({"bundle": key(p), "child": (r.get("ChildProduct") or {}).get("Name") or "classification component",
                                                 "reason": "classification component" if r["ChildProductClassificationId"] else "optional (not default)"})
            continue
        comps.append({"parent": pid, "child": r["ChildProductId"], "Quantity": int(r["Quantity"] or 1),
                      "Sequence": r["Sequence"], "Include": r["DoesBundlePriceIncludeChild"]})
# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
need = {c["child"] for c in comps} - set(prods)
if need:
    for p in S.query(f"SELECT {FIELDS} FROM Product2 WHERE Id IN ({ids_in(need)})"):
        prods[p["Id"]] = p; report["auto_added_children"].append(key(p))

for p in prods.values():
    if not key(p):
        report["skipped"].append(f"{p['Name']} ({p['Id']}): no SKU or ProductCode"); continue
    if not p["StockKeepingUnit"]:
        report["key_fallback"].append(f"{p['Name']}: no SKU, using ProductCode {p['ProductCode']} as target SKU")
prods = {i: p for i, p in prods.items() if key(p)}

# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
tgt_models = T.query("SELECT Id, Name, SellingModelType, PricingTerm, PricingTermUnit FROM ProductSellingModel WHERE Status='Active'")
def sig(m):
    return (m["SellingModelType"], m.get("PricingTerm"), m.get("PricingTermUnit"))
by_sig = {}
for m in tgt_models:
    by_sig.setdefault(sig(m), m["Name"])
tgt_names = {m["Name"] for m in tgt_models}
src_models = {m["Id"]: m for m in S.query("SELECT Id, Name, SellingModelType, PricingTerm, PricingTermUnit FROM ProductSellingModel")}
def remap(mid):
    m = src_models[mid]
    t = by_sig.get(sig(m)) or (m["Name"] if m["Name"] in tgt_names else None)
    if not t:
        t = m["Name"]
        if t not in report["new_models"]:
            report["new_models"].append(t)
    if t != m["Name"]:
        report["model_remap"][m["Name"]] = t
    return t, m["SellingModelType"], m.get("PricingTermUnit")

psmo_rows, model_of = [], {}
src_psmo = S.query(f"SELECT Product2Id, ProductSellingModelId, IsDefault FROM ProductSellingModelOption WHERE Product2Id IN ({ids_in(prods)})")
for r in src_psmo:
    name, typ, unit = remap(r["ProductSellingModelId"])
    psmo_rows.append({"StockKeepingUnit": key(prods[r["Product2Id"]]), "SellingModelName": name, "SellingModelType": typ,
                      "IsDefault": "TRUE" if r["IsDefault"] else "FALSE", "PricingTermUnit": unit})
    model_of.setdefault(r["Product2Id"], set()).add(name)
default_type = next((m["SellingModelType"] for m in tgt_models if m["Name"] == a.default_model), "OneTime")
for pid, p in prods.items():
    if pid not in model_of:
        psmo_rows.append({"StockKeepingUnit": key(p), "SellingModelName": a.default_model, "SellingModelType": default_type, "IsDefault": "TRUE"})
        model_of[pid] = {a.default_model}
        report["warnings"].append(f"{key(p)}: no selling model in source, defaulted to {a.default_model}")

# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
tgt_cur = T.query("SELECT IsoCode, ConversionRate, DecimalPlaces, IsCorporate FROM CurrencyType WHERE IsActive=true")
src_multi = "CurrencyIsoCode" in [f["name"] for f in S.rest("GET", "sobjects/PricebookEntry/describe")["fields"]]
cur_sel = ", CurrencyIsoCode" if src_multi else ""
pbe_rows = []
for e in S.query(f"SELECT Product2Id, Pricebook2.Name, Pricebook2.IsStandard, ProductSellingModelId, UnitPrice, IsActive{cur_sel} "
                 f"FROM PricebookEntry WHERE Product2Id IN ({ids_in(prods)}) AND IsActive = true"):
    p = prods[e["Product2Id"]]
    src_book = e["Pricebook2"]["Name"]
    if not e["ProductSellingModelId"]:
        report["skipped_pbes"].append(f"{key(p)} / {src_book}: no selling model (legacy entry, not usable for RCA quoting)"); continue
    tb = "Standard Price Book" if e["Pricebook2"]["IsStandard"] else book_map.get(src_book)
    if not tb:
        report["skipped_pbes"].append(f"{key(p)} / {src_book}: book not mapped"); continue
    name = remap(e["ProductSellingModelId"])[0]
    src_c = e.get("CurrencyIsoCode") or "USD"
    if a.currencies == "derive":
        base = next((c for c in tgt_cur if c["IsoCode"] == src_c), None)
        rate0 = base["ConversionRate"] if base else 1.0
        for c in tgt_cur:
            pbe_rows.append({"StockKeepingUnit": key(p), "SellingModelName": name, "PriceBookName": tb, "CurrencyIsoCode": c["IsoCode"],
                             "UnitPrice": round(e["UnitPrice"] / rate0 * c["ConversionRate"], int(c["DecimalPlaces"])), "IsActive": "TRUE"})
    else:
        pbe_rows.append({"StockKeepingUnit": key(p), "SellingModelName": name, "PriceBookName": tb, "CurrencyIsoCode": src_c,
                         "UnitPrice": e["UnitPrice"], "IsActive": "TRUE"})
# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
seen, dedup = set(), []
for r in pbe_rows:
    k = (r["StockKeepingUnit"], r["SellingModelName"], r["PriceBookName"], r["CurrencyIsoCode"])
    if k not in seen:
        seen.add(k); dedup.append(r)
pbe_rows = dedup

# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
tfam = {v["value"] for f in T.rest("GET", "sobjects/Product2/describe")["fields"] if f["name"] == "Family" for v in f["picklistValues"] if v["active"]}
prod_rows = []
for p in prods.values():
    if p["Family"] and p["Family"] not in tfam:
        report["family_not_in_target"].append(f"{key(p)}: {p['Family']}")
    prod_rows.append({"StockKeepingUnit": key(p), "Name": p["Name"], "ProductCode": p["ProductCode"] or key(p),
                      "Type": "Bundle" if p["Type"] == "Bundle" else "Simple", "Description": p["Description"], "Family": p["Family"],
                      "IsActive": "TRUE" if p["IsActive"] else "FALSE", "IsAssetizable": "TRUE" if p["IsAssetizable"] else "FALSE",
                      "QuantityUnitOfMeasure": p["QuantityUnitOfMeasure"], "DisplayUrl": p["DisplayUrl"]})
    if p["IsSoldOnlyWithOtherProds"]:
        report["warnings"].append(f"{key(p)}: sold only with other products - will not be placed in a category")
existing = {r["StockKeepingUnit"] for r in T.query(f"SELECT StockKeepingUnit FROM Product2 WHERE StockKeepingUnit IN ({ids_in([r['StockKeepingUnit'] for r in prod_rows])})")}
report["conflicts"] = sorted(existing)

comp_rows = [{"ParentSKU": key(prods[c["parent"]]), "ChildSKU": key(prods[c["child"]]), "Quantity": c["Quantity"],
              "Sequence": c["Sequence"], "DoesBundlePriceIncludeChild": "TRUE" if c["Include"] else "FALSE"} for c in comps if c["parent"] in prods]

# RC-25 Catalog · Product Load & Quotability Setup (Revenue Cloud Advanced)
def slug(x):
    return re.sub(r"[^A-Z0-9]+", "-", (x or "").upper()).strip("-")[:40]
place_rows = []
if cat_names:
    for r in S.query(f"SELECT ProductId, IsPrimaryCategory, ProductCategory.Name, ProductCategory.Code, ProductCategory.Catalog.Name, "
                     f"ProductCategory.Catalog.Code, ProductCategory.ParentCategory.Name, ProductCategory.ParentCategory.Code "
                     f"FROM ProductCategoryProduct WHERE ProductId IN ({ids_in(prods)}) AND ProductCategory.Catalog.Name IN ({ids_in(cat_names)})"):
        p = prods[r["ProductId"]]
        if p["IsSoldOnlyWithOtherProds"]:
            continue
        pc = r["ProductCategory"]; cat = pc["Catalog"]; par = pc.get("ParentCategory")
        cat_code = cat.get("Code") or "CAT-" + slug(cat["Name"])
        par_code = (par.get("Code") or f"{cat_code}-{slug(par['Name'])}") if par else None
        code = pc.get("Code") or f"{par_code or cat_code}-{slug(pc['Name'])}"
        place_rows.append({"StockKeepingUnit": key(p), "CatalogCode": cat_code, "CatalogName": cat["Name"], "CategoryCode": code,
                           "CategoryName": pc["Name"], "ParentCategoryCode": par_code, "IsPrimaryCategory": "TRUE" if r["IsPrimaryCategory"] else "FALSE"})
        if par and not any(x["CategoryCode"] == par_code for x in place_rows):
            report["warnings"].append(f"parent category {par['Name']} is created without products")

lists = {"Types": ["Simple", "Bundle"], "Families": sorted(tfam), "SellingModels": sorted(tgt_names | set(report["new_models"])),
         "SellingModelTypes": ["OneTime", "TermDefined", "Evergreen"], "Currencies": [c["IsoCode"] for c in tgt_cur],
         "PriceBooks": ["Standard Price Book"] + sorted(set(book_map.values())), "Booleans": ["TRUE", "FALSE"], "UnitsOfMeasure": ["Each"]}
build(a.out, lists, {"Products": prod_rows, "SellingModelOptions": psmo_rows, "PriceBookEntries": pbe_rows,
                     "BundleComponents": comp_rows, "CatalogPlacement": place_rows})
report["counts"] = {"products": len(prod_rows), "sellingModelOptions": len(psmo_rows), "priceBookEntries": len(pbe_rows),
                    "bundleComponents": len(comp_rows), "catalogPlacements": len(place_rows)}
json.dump(report, open(a.out.replace(".xlsx", "-report.json"), "w"), indent=1)
print(json.dumps(report, indent=1))
```

### `verify.py` — Active / selling model / price book / catalog checks + simple-line test quote
```python
"""Verify products are active, have selling models, are priced, discoverable, and quotable.

usage: python3 verify.py <org> <SKU,SKU,...> <pricebook name> [--quote] [--currency USD] [--catalog CODE]
"""
import argparse, json, datetime, sys
sys.path.insert(0, ".")
from rca_loader import Org, ids_in

ap = argparse.ArgumentParser()
ap.add_argument("org"); ap.add_argument("skus"); ap.add_argument("book")
ap.add_argument("--quote", action="store_true"); ap.add_argument("--currency", default="USD")
ap.add_argument("--catalog"); ap.add_argument("--bundle-method", default="System")
ap.add_argument("--account", default="MMTEST Account")
a = ap.parse_args()
o = Org(a.org)
skus = a.skus.split(",")
report = {"checks": {}, "fail": []}

prods = o.query(f"SELECT Id, StockKeepingUnit, Name, IsActive, Type, ConfigureDuringSale FROM Product2 WHERE StockKeepingUnit IN ({ids_in(skus)})")
P = {p["StockKeepingUnit"]: p for p in prods}
for k in skus:
    if k not in P:
        report["fail"].append(f"{k}: product missing")
    elif not P[k]["IsActive"]:
        report["fail"].append(f"{k}: inactive")
report["checks"]["active"] = {k: P[k]["IsActive"] for k in P}

psmo = o.query(f"SELECT Product2.StockKeepingUnit, ProductSellingModelId, ProductSellingModel.Name, ProductSellingModel.SellingModelType, IsDefault FROM ProductSellingModelOption WHERE Product2.StockKeepingUnit IN ({ids_in(skus)})")
report["checks"]["sellingModels"] = {}
for r in psmo:
    report["checks"]["sellingModels"].setdefault(r["Product2"]["StockKeepingUnit"], []).append(
        r["ProductSellingModel"]["Name"] + (" (default)" if r["IsDefault"] else ""))
for k in P:
    if k not in report["checks"]["sellingModels"]:
        report["fail"].append(f"{k}: no selling model option")

book = o.query(f"SELECT Id, IsActive FROM Pricebook2 WHERE Name = '{a.book}'" if a.book != "Standard Price Book"
               else "SELECT Id, IsActive FROM Pricebook2 WHERE IsStandard = true")[0]
pbe = o.query(f"SELECT Id, Product2Id, Product2.StockKeepingUnit, ProductSellingModelId, ProductSellingModel.Name, UnitPrice, IsActive, CurrencyIsoCode FROM PricebookEntry WHERE Pricebook2Id = '{book['Id']}' AND Product2.StockKeepingUnit IN ({ids_in(skus)})")
report["checks"]["priceBook"] = {}
for r in pbe:
    report["checks"]["priceBook"].setdefault(r["Product2"]["StockKeepingUnit"], {}).setdefault(
        r["ProductSellingModel"]["Name"], {})[r["CurrencyIsoCode"]] = r["UnitPrice"]
for r in psmo:
    k, m = r["Product2"]["StockKeepingUnit"], r["ProductSellingModel"]["Name"]
    if a.currency not in report["checks"]["priceBook"].get(k, {}).get(m, {}):
        report["fail"].append(f"{k}/{m}: no active {a.currency} entry in {a.book}")

if a.catalog:
    cat = o.query(f"SELECT Id FROM ProductCatalog WHERE Code = '{a.catalog}'")
    if cat:
        try:
            res = o.rest("POST", "connect/cpq/products", {"catalogId": cat[0]["Id"]})
            found = {p.get("productCode") or p.get("name") for p in (res.get("result") or res.get("products") or [])}
            report["checks"]["discoverable"] = sorted(x for x in found if x)
        except RuntimeError as e:
            report["checks"]["discoverable"] = f"error: {e}"[:600]

if a.quote:
    acct = o.query(f"SELECT Id FROM Account WHERE Name = '{a.account}' LIMIT 1")
    acct_id = acct[0]["Id"] if acct else o.create("Account", [{"Name": a.account, "CurrencyIsoCode": a.currency}])[0][1]
    today = datetime.date.today().isoformat()
    recs = [{"referenceId": "refQuote", "record": {"attributes": {"type": "Quote", "method": "POST"},
             "Name": f"MMTEST Quotability Check - {a.book} - {a.currency}", "QuoteAccountId": acct_id,
             "CurrencyIsoCode": a.currency, "Pricebook2Id": book["Id"]}}]
    n = 0
    models = {r["ProductSellingModelId"]: r["ProductSellingModel"]["SellingModelType"] for r in psmo}
    pterm = {r["Id"]: r["PricingTermUnit"] for r in o.query("SELECT Id, PricingTermUnit FROM ProductSellingModel")}
    for e in pbe:
        if e["CurrencyIsoCode"] != a.currency or not e["IsActive"]:
            continue
        n += 1
        line = {"attributes": {"type": "QuoteLineItem", "method": "POST"}, "QuoteId": "@{refQuote.id}",
                "Product2Id": e["Product2Id"], "PricebookEntryId": e["Id"],
                "Quantity": 1, "StartDate": today}  # ProductSellingModelId is derived from the PBE (not createable)
        mt = models.get(e["ProductSellingModelId"])
        if mt in ("TermDefined", "Evergreen"):
            line["PeriodBoundary"] = "Anniversary"  # required for subscription lines
            unit = pterm.get(e["ProductSellingModelId"]) or "Months"
            line["BillingFrequency"] = {"Annual": "Annual", "Months": "Monthly", "Quarterly": "Quarterly",
                                        "Semi-Annual": "Semi-Annual"}.get(unit, "Monthly")
        if mt == "TermDefined":
            line["SubscriptionTerm"] = 1  # counted in the selling model PricingTermUnit (1 = one year for Term Annual)
        recs.append({"referenceId": f"refLine{n}", "record": line})
    body = {"pricingPref": "System", "configurationPref": {"configurationMethod": a.bundle_method},
            "graph": {"graphId": "mmtestQuote", "records": recs}}
    try:
        res = o.rest("POST", "connect/rev/sales-transaction/actions/place", body)
        report["checks"]["placeResponse"] = {k: res.get(k) for k in ("isSuccess", "salesTransactionId", "errorResponse", "statusURL")}
        qid = res.get("salesTransactionId")
        if qid:
            qli = o.query(f"SELECT Product2.StockKeepingUnit, ProductSellingModel.Name, Quantity, ListPrice, UnitPrice, TotalPrice, ParentQuoteLineItemId FROM QuoteLineItem WHERE QuoteId = '{qid}' ORDER BY CreatedDate")
            report["checks"]["quoteLines"] = [
                {"sku": q["Product2"]["StockKeepingUnit"], "model": (q.get("ProductSellingModel") or {}).get("Name"),
                 "qty": q["Quantity"], "list": q["ListPrice"], "unit": q["UnitPrice"], "total": q["TotalPrice"],
                 "child": bool(q["ParentQuoteLineItemId"])} for q in qli]
            report["checks"]["quoteId"] = qid
            if not res.get("isSuccess"):
                report["fail"].append("place returned isSuccess=false")
        else:
            report["fail"].append("place returned no quote id")
    except RuntimeError as e:
        report["fail"].append(f"place failed: {e}"[:1500])

print(json.dumps(report, indent=1, default=str))
sys.exit(1 if report["fail"] else 0)
```

### `bundle_quote.py` — Static bundle test quote (root + components + QuoteLineRelationship)
```python
"""Quote a static bundle via Place: root line + child lines + QuoteLineRelationship per component."""
import json, datetime, sys
sys.path.insert(0, '.')
from rca_loader import Org
org, root_sku, book_name, cur, method = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], (sys.argv[5] if len(sys.argv) > 5 else "System")
o = Org(org)
acct = o.query("SELECT Id FROM Account WHERE Name='MMTEST Account' LIMIT 1")[0]['Id']
book = o.query("SELECT Id FROM Pricebook2 WHERE IsStandard=true" if book_name == "Standard Price Book" else f"SELECT Id FROM Pricebook2 WHERE Name='{book_name}'")[0]['Id']
def pbe(pid):
    r = o.query(f"SELECT Id, Product2Id, ProductSellingModelId FROM PricebookEntry WHERE Pricebook2Id='{book}' AND Product2Id='{pid}' AND CurrencyIsoCode='{cur}' AND IsActive=true ORDER BY ProductSellingModel.SellingModelType LIMIT 1")
    if not r: raise SystemExit(f"no {cur} PBE in {book_name} for {pid}")
    return r[0]
root = o.query(f"SELECT Id FROM Product2 WHERE StockKeepingUnit='{root_sku}'")[0]['Id']
comps = o.query(f"SELECT Id, ChildProductId, Quantity, DoesBundlePriceIncludeChild, ProductRelationshipTypeId FROM ProductRelatedComponent WHERE ParentProductId='{root}' AND ChildProductId != null ORDER BY Sequence")
today = datetime.date.today().isoformat()
rp = pbe(root)
recs = [{"referenceId": "q", "record": {"attributes": {"type": "Quote", "method": "POST"}, "Name": f"MMTEST Bundle Quote {root_sku} {book_name} {cur}",
         "QuoteAccountId": acct, "CurrencyIsoCode": cur, "Pricebook2Id": book}},
        {"referenceId": "root", "record": {"attributes": {"type": "QuoteLineItem", "method": "POST"}, "QuoteId": "@{q.id}",
         "Product2Id": root, "PricebookEntryId": rp['Id'], "Quantity": 1, "StartDate": today}}]
for i, c in enumerate(comps):
    cp = pbe(c['ChildProductId'])
    recs.append({"referenceId": f"c{i}", "record": {"attributes": {"type": "QuoteLineItem", "method": "POST"}, "QuoteId": "@{q.id}",
                 "Product2Id": c['ChildProductId'], "PricebookEntryId": cp['Id'], "Quantity": c['Quantity'], "StartDate": today}})
    recs.append({"referenceId": f"r{i}", "record": {"attributes": {"type": "QuoteLineRelationship", "method": "POST"},
                 "MainQuoteLineId": "@{root.id}", "AssociatedQuoteLineId": f"@{{c{i}.id}}",
                 "ProductRelatedComponentId": c['Id'], "ProductRelationshipTypeId": c['ProductRelationshipTypeId'],
                 "AssociatedQuoteLinePricing": "IncludedInBundlePrice" if c['DoesBundlePriceIncludeChild'] else "NotIncludedInBundlePrice",
                 "AssociatedQuantScaleMethod": "Proportional"}})
body = {"pricingPref": "System", "configurationPref": {"configurationMethod": method}, "graph": {"graphId": "bundle", "records": recs}}
try:
    r = o.rest("POST", "connect/rev/sales-transaction/actions/place", body)
except RuntimeError as e:
    print("ERR", str(e)[:1500]); sys.exit(1)
qid = r.get('salesTransactionId')
lines = o.query(f"SELECT Id, Product2.StockKeepingUnit, Quantity, ListPrice, TotalPrice FROM QuoteLineItem WHERE QuoteId='{qid}'")
rels = o.query(f"SELECT MainQuoteLine.Product2.StockKeepingUnit, AssociatedQuoteLine.Product2.StockKeepingUnit FROM QuoteLineRelationship WHERE MainQuoteLine.QuoteId='{qid}'")
q = o.query(f"SELECT TotalPrice, GrandTotal FROM Quote WHERE Id='{qid}'")[0]
print(json.dumps({"isSuccess": r.get('isSuccess'), "quoteId": qid, "quoteTotal": q,
  "lines": [(l['Product2']['StockKeepingUnit'], l['Quantity'], l['ListPrice'], l['TotalPrice']) for l in lines],
  "relationships": [(x['MainQuoteLine']['Product2']['StockKeepingUnit'], x['AssociatedQuoteLine']['Product2']['StockKeepingUnit']) for x in rels]}, indent=1, default=str))
```
