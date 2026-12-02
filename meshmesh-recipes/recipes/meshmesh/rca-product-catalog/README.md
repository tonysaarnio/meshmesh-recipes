# Revenue Cloud Advanced: Product Load and Quotability Setup

MeshMesh recipe that adds simple products and static bundles to the Revenue Cloud Advanced catalog, from another org or from an Excel workbook, and proves they are quotable. It is recipe 1 of a series. The next one is "Configurable Bundle & CML Rules Setup".

This folder is not a Salesforce DX project. It holds a Python loader, workbooks, and an Apex cleanup script that the agent runs from one working folder. Do not run `sf project deploy start` against it.

## Install this recipe into MeshMesh

`recipe.md` is the entry file. MeshMesh treats the upload as this recipe only when `recipe.md` is at the root of the folder or zip, beside the supporting files. Scripts end in `.txt` because references don't accept executable files.

1. Clone the repo, or download this folder from GitHub. Leave `recipe.md` at the top of the folder.
2. If you zip it, zip the files in this folder so `recipe.md` is at the root of the zip.
3. In MeshMesh, open **Library**.
4. Choose **New → Reference → Upload Files**.
5. Drag in this folder, or the zip. Give it the name **RCA Product Load and Quotability Setup**.
6. Confirm the reference contains `recipe.md`, the three `.xlsx` files, the report JSON, the six `.py.txt` scripts, and `cleanup.apex.txt`.
7. Share it with your workspace if other people should run it: open the reference, click **Share**, and set access to your organization. See [Creating and Sharing Recipes](https://docs.meshmesh.io/guides/recipes).
8. To run it, attach the recipe to a MeshMesh agent as a reference. The agent asks the setup questions in Step 1 of `recipe.md` before it changes anything.

## What an agent should do with this repo

If you were asked to deploy this GitHub path into a Salesforce org:

1. Read this README and `recipe.md`. Tell the person this is a MeshMesh recipe that loads data, not a metadata package.
2. Confirm `sf` and Python 3 with `pandas` and `openpyxl` are installed.
3. Confirm the target org (and the source org for an org copy) with `sf org display --target-org <alias> --json`. Report alias, username, org id, instance URL, and connected status. Do not print the access token. When several orgs are connected, ask which one. On an org id mismatch, stop.
4. Copy all files into one working folder and restore the script names:
   ```bash
   for f in *.py.txt *.jsx.txt *.apex.txt; do [ -e "$f" ] && mv "$f" "${f%.txt}"; done
   ```
5. Ask the Step 1 questions. Run Step 4 (validate, no writes) and show the result before Step 5 (load). Loading is a data load and needs explicit approval.
6. Run the Step 6 verification, then ask before cleaning up test quotes or `MMTEST-` products (Step 7).

## Components

| File | Purpose |
|------|---------|
| `recipe.md` | The full recipe, with the scripts embedded. |
| `rca-product-catalog-template.xlsx` | Blank upload template. |
| `mmtest-products.xlsx` | Filled example. |
| `org-copy-extract.xlsx`, `org-copy-extract-report.json` | Example org-copy output. |
| `build_template.py.txt`, `gen_template.py.txt` | Build the template workbook, with the target org's dropdown values. |
| `rca_loader.py.txt` | Validator, loader, and post-load refresh shared by both paths. |
| `org_copy.py.txt` | Org-to-org extractor that writes a workbook and a report. |
| `verify.py.txt` | Active, selling model, price book, and catalog checks, plus a simple-line test quote. |
| `bundle_quote.py.txt` | Static bundle test quote. |
| `cleanup.apex.txt` | Test-data removal. Edit its SKU, catalog, and book lists first. |

## Prerequisites

- Revenue Cloud Advanced with Product Catalog Management and Salesforce Pricing on, an active pricing procedure, and active pricing decision tables.
- An admin user, or Product Catalog Management Designer and Salesforce Pricing Design Time access.
- Python 3 with `pandas` and `openpyxl`, and the Salesforce CLI authenticated to the target org (and the source org for an org copy).

## Known gotchas

- Run every command from the working folder. The scripts import `rca_loader` from `.`.
- Standard price book entries are always created, because custom entries need one.
- Prices derived from exchange rates are estimates. Confirm before loading.
- See the Troubleshooting section of `recipe.md` for the Place API, billing frequency, and search index errors.

## Scope and limitations

- Simple products and static bundles only. Configurable bundles are not in this recipe.
- Org copy converts configurable bundles to static bundles with default components only, and reports what it dropped.
- Cleanup deletes data. It always asks first.
