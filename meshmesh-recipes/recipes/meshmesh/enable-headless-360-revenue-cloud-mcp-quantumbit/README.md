# Enable the Headless 360 Revenue Cloud MCP (QuantumBit)

Post-spin MeshMesh recipe for a QuantumBit org that already has Headless 360 and the Revenue Cloud agentic APIs enabled. It deploys an External Client App and two permission sets, then walks a person through adding a custom connector in a desktop MCP client.

This folder is not a ready-to-deploy Salesforce DX project. The metadata files are flat, next to `recipe.md`. `sfdx-project.json` is here so the agent can rebuild the `force-app/main/default/...` layout (listed in `recipe.md`) in a working directory. Do not run `sf project deploy start` against this folder as it stands.

## Install this recipe into MeshMesh

`recipe.md` is the entry file. The metadata files next to it are part of the recipe. MeshMesh treats the upload as this recipe only when `recipe.md` is at the root of the folder or zip, beside those files.

1. Clone the repo, or download this folder from GitHub. Leave `recipe.md` at the top of the folder.
2. If you zip it, zip the files in this folder so `recipe.md` is at the root of the zip. A zip of a parent folder, with `recipe.md` one level down, will not install as this recipe.
3. In MeshMesh, open **Library**.
4. Choose **New → Reference → Upload Files**.
5. Drag in this folder, or the zip. Give it the name **Enable Headless 360 Revenue Cloud MCP (QuantumBit)**.
6. Confirm the reference contains `recipe.md`, `manual-steps.md`, `sfdx-project.json`, the four `H360_RevCloud_MCP*` ECA files, and the two `Rev_Agentic_API_*` permission sets.
7. Share it with your workspace if other people should run it: open the reference, click **Share**, and set access to your organization. See [Creating and Sharing Recipes](https://docs.meshmesh.io/guides/recipes).
8. To run it, attach the recipe to a MeshMesh agent as a reference. The agent reads `recipe.md` and follows it. Tell it which org to use.

## What an agent should do with this repo

If you were asked to deploy this GitHub path into a Salesforce org:

1. Read this README and `recipe.md`. Tell the person this is a MeshMesh recipe with a metadata deploy inside it, not a package to deploy as is.
2. Confirm `sf` is installed. This recipe does not need CumulusCI.
3. Confirm the target org with `sf org display --target-org <alias> --json`. Report alias, username, org id, instance URL, and connected status. Do not print the access token. If the alias is missing, start `sf org login web` and pause for the browser login. If they gave an expected org id, it must match exactly. On a mismatch, stop.
4. Rebuild the `force-app` layout from `recipe.md` in a working directory, then run the Phase 0 check-only deploy of the permission sets. If it fails with `Unknown user permission: RevAgenticApiAccess`, stop. The org does not have the agentic APIs.
5. Show the plan (Phases 1 and 2 of `recipe.md`) and the users who will get permission sets before changing the org. Ask for confirmation, then deploy.
6. Phase 3 and Phase 4 are done by a human in the desktop client. Hand them `manual-steps.md` (Parts 1.4, 3 and 4) and list what you could not run.
7. Run the verification queries in `recipe.md` and summarize what changed and what is left.

## Overview

When it finishes:

- `H360_RevCloud_MCP` exists as an OAuth-enabled External Client App with the `MCP` scope, PKCE, and an optional secret.
- **Rev Agentic API Access** is assigned to the sales rep and admin. **Rev Agentic API Admin** is assigned to the admin.
- The person has added a custom connector, signed in, and confirmed that accounts, quotes, and catalog import work.

## Components

| File | Purpose |
|------|---------|
| `recipe.md` | Steps the MeshMesh agent follows, in phases 0 to 4. |
| `manual-steps.md` / `manual-steps.html` | Standalone, all-UI version of the setup, plus the connector and test steps for the human. |
| `sfdx-project.json` | Source API 65.0 project file for the rebuilt layout. |
| `H360_RevCloud_MCP.eca-meta.xml` | External Client App. Replace `{{CONTACT_EMAIL}}` before deploying. |
| `H360_RevCloud_MCP_oauth.ecaOauth-meta.xml` | OAuth scopes. |
| `H360_RevCloud_MCP_glbloauth.ecaGlblOauth-meta.xml` | Callback URL, PKCE, secret settings. |
| `H360_RevCloud_MCP_oauthPlcy.ecaOauthPlcy-meta.xml` | Permitted users, IP, and refresh token policy. |
| `Rev_Agentic_API_Access.permissionset-meta.xml` | `RevAgenticApiAccess` for quotes, orders, approvals, assets. |
| `Rev_Agentic_API_Admin.permissionset-meta.xml` | `RevAgenticApiAdminAccess` for catalog import. |

## Prerequisites

- A QuantumBit org with Headless 360 and the Revenue Cloud agentic APIs enabled. This recipe does not provision them.
- System Administrator access, and the org alias used literally in commands.
- A desktop MCP client that allows custom connectors with OAuth. The ECA callback is `https://claude.ai/api/mcp/auth_callback`. Change `callbackUrl` first if your client uses another one.
- The org's H360 Revenue Cloud MCP endpoint URL.

## Known gotchas

- System Administrator does not include the agentic API permissions. Without the permission sets, users see "You don't have permission to take this action."
- Sign in to the same org that owns the ECA, through its My Domain URL. Otherwise you get `OAUTH_AUTHORIZATION_BLOCKED`.
- Deploy all four ECA components in one deploy. If the OAuth settings fail, the other three fail too.
- ECA scope tokens are `Api,RefreshToken,OfflineAccess,MCP,SFApiPlatform`. `SFAP` is invalid.
- A new ECA can take up to 10 minutes before sign-in works.

## Scope and limitations

- One ECA and two permission sets, assigned to the users you name. It does not enable Headless 360 or the agentic APIs.
- Connector setup and the Phase 4 prompts are done by a person in the desktop client. The agent cannot run them.
- `manual-steps.html` loads a stylesheet script from the MeshMesh assets host, so it renders fully only with network access.
