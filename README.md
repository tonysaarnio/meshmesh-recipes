# MeshMesh recipes: Revenue Cloud post-spin demo recipes

MeshMesh recipes for a Salesforce Revenue Cloud demo org that already exists and already has Revenue Cloud set up. QuantumBit is the usual target. They cover follow-on work: promotions, agents, collections, dashboards and the Headless 360 MCP. Org creation and the base Revenue Cloud build stay in [rlm-base-dev](https://github.com/bgaldino/rlm-base-dev) (`prepare_rlm_org`).

## What's here

- **`recipes/`**: one folder per recipe. Each has a `recipe.md` plus the metadata, Apex, flows, templates and scripts it uses. Most also have a `README.md` with the MeshMesh install guide and agent deploy rules.
- **`catalog.json`**: a machine-readable index of every recipe folder.
- **`skills/`**: exported Claude and Cursor skills (`skills/claude/<name>/`, `skills/cursor/<name>/`, entry file `SKILL.md`).
- **`scripts/build_catalog.py`**: regenerates `catalog.json` from each recipe's first line.

## Using a recipe

- Open its `recipe.md`, fill in the placeholders (`{{ORG_ALIAS}}` and others) and follow the steps. Files ending in `.txt` (for example `script.py.txt`) are scripts; rename them before running.
- To load one into MeshMesh, upload the recipe folder (or a zip of its files, with `recipe.md` at the root) in **Library → New → Reference → Upload Files**. See the recipe's own `README.md`.
- Recipes target a QuantumBit-based Revenue Cloud org unless stated otherwise. Try them on a sandbox or demo org first.

## Adding a recipe

1. Create `recipes/rc-<NN>-<short-name>/` (lower-kebab-case) with `recipe.md` at its root.
2. Make the first line `# RC-<NN> <Area> · <Title>`. The tens digit of `NN` picks the catalog area: 0-1 Foundation, 2 Catalog, 3 Quoting, 4 Deal Desk, 5 Documents, 6 Lifecycle, 7 Enablement, 8 Analytics.
3. Run `python3 scripts/build_catalog.py`, then add the row to the library index below.

## Library index

### Foundation

| ID | Title | Folder |
|----|-------|--------|
| RC-12 | Enable the Headless 360 (H360) Revenue Cloud MCP on a QuantumBit Org | [`recipes/rc-12-h360-revenue-cloud-mcp/`](recipes/rc-12-h360-revenue-cloud-mcp/) |

### Catalog

| ID | Title | Folder |
|----|-------|--------|
| RC-25 | Product Load & Quotability Setup (Revenue Cloud Advanced) | [`recipes/rc-25-rca-product-catalog/`](recipes/rc-25-rca-product-catalog/) |
| RC-26 | Promotions (Automatic + Coupon) on Quotes | [`recipes/rc-26-promotions-automatic-coupon/`](recipes/rc-26-promotions-automatic-coupon/) |

### Quoting

| ID | Title | Folder |
|----|-------|--------|
| RC-37 | Revenue Cloud Agents: Quote Management + Billing Assistant (QuantumBit) | [`recipes/rc-37-quote-billing-agents/`](recipes/rc-37-quote-billing-agents/) |

### Analytics

| ID | Title | Folder |
|----|-------|--------|
| RC-86 | Collections App, Payment Promises and Dunning Orchestration | [`recipes/rc-86-collections-payment-promises-dunning/`](recipes/rc-86-collections-payment-promises-dunning/) |
| RC-87 | Revenue Insights Agent: Full Setup and Demo (QuantumBit) | [`recipes/rc-87-revenue-insights-agent/`](recipes/rc-87-revenue-insights-agent/) |
| RC-88 | Revenue Management Intelligence End-to-End Dashboard | [`recipes/rc-88-revenue-management-intelligence-dashboard/`](recipes/rc-88-revenue-management-intelligence-dashboard/) |

## Notes

- Salesforce, Revenue Cloud, Agentforce and QuantumBit are trademarks of Salesforce, Inc. This library is not an official Salesforce product.
- The CumulusCI `qbrix` feature flag is the xDO base layer for an org build. It is not this repository.
