# RC-12 Foundation · Enable the Headless 360 (H360) Revenue Cloud MCP on a QuantumBit Org

## Purpose
Make a QuantumBit (Revenue Cloud Advanced template) org's Headless 360 Revenue Cloud MCP server usable from a desktop MCP client that supports custom connectors with OAuth (for example, a desktop AI assistant whose OAuth callback is `https://claude.ai/api/mcp/auth_callback`).

End state:
- An External Client App (ECA) named `H360_RevCloud_MCP` in the org. It is OAuth-enabled with the `MCP` scope, PKCE, an optional secret, and the desktop client's callback URL.
- Two permission sets, **Rev Agentic API Access** and **Rev Agentic API Admin**, assigned to the sales rep user and the admin user.
- The human has added a custom connector in the desktop client, signed in, and confirmed that accounts, quotes and catalog import work.

## Assumptions
- The org was created from the QuantumBit template, and Headless 360 / Revenue Cloud agentic APIs are **already enabled**. This recipe does not provision them.
- The org already has Revenue Cloud users. The QuantumBit sales rep uses the **RLM Sales Representative** profile, and the admin uses **System Administrator**.
- External Client Apps are enabled (the default on current orgs).

## Prerequisites
**Connections:** Salesforce org (System Administrator) connected to MeshMesh.
**Human needs:** the desktop MCP client installed, with permission to add custom connectors (if *Add custom connector* is missing, a workspace admin has disabled it).
**Skills to use:** `metadata` skill for deploy formats.

## Placeholders
| Placeholder | Meaning | Example |
|---|---|---|
| `{{ORG_ALIAS}}` | Connected org alias | `my-quantumbit-org` |
| `{{MY_DOMAIN}}` | Org My Domain host | `acme-dev.my.salesforce.com` |
| `{{CONTACT_EMAIL}}` | ECA contact email (admin email) | `admin@acme.com` |
| `{{SALES_REP_USERNAME}}` | RLM Sales Rep username | `salesrep...@salesforce.com` |
| `{{ADMIN_USERNAME}}` | Admin username (catalog import) | `admin...@salesforce.com` |
| `{{MCP_ENDPOINT}}` | The org's H360 Revenue Cloud MCP endpoint | `https://api.salesforce.com/platform/mcp/v1/...` |
| `{{CONNECTOR_NAME}}` | Connector display name, include the org | `H360-QuantumBit-Connector` |
| `{{ACCOUNT_NAME}}` | Account for the Phase 4 quote test | `Acme Corp` |
| `{{PRODUCT_NAME}}` | Product for the Phase 4 quote test | `QuantumBit Subscription` |

Supporting files use source format (API 65.0). If the reference stores them without folders, rebuild this layout before deploying:
```
sfdx-project.json
force-app/main/default/externalClientApps/H360_RevCloud_MCP.eca-meta.xml
force-app/main/default/extlClntAppOauthSettings/H360_RevCloud_MCP_oauth.ecaOauth-meta.xml
force-app/main/default/extlClntAppGlobalOauthSets/H360_RevCloud_MCP_glbloauth.ecaGlblOauth-meta.xml
force-app/main/default/extlClntAppOauthPolicies/H360_RevCloud_MCP_oauthPlcy.ecaOauthPlcy-meta.xml
force-app/main/default/permissionsets/Rev_Agentic_API_Access.permissionset-meta.xml
force-app/main/default/permissionsets/Rev_Agentic_API_Admin.permissionset-meta.xml
```

---

## Phase 0: Pre-flight (agent)

1. Confirm the org connection and capture the instance URL (this is `{{MY_DOMAIN}}`):
   ```bash
   sf org display --target-org {{ORG_ALIAS}} --json
   ```
2. **Gate: Revenue Cloud agentic permissions must exist.** Validate the permission sets with a check-only deploy:
   ```bash
   sf project deploy start --source-dir force-app/main/default/permissionsets --dry-run --target-org {{ORG_ALIAS}} --json
   ```
   - If it succeeds, continue.
   - If it fails with `Unknown user permission: RevAgenticApiAccess` / `RevAgenticApiAdminAccess`, **STOP** and tell the user that the org doesn't have Revenue Cloud agentic APIs enabled yet, so it needs a QuantumBit / RCA template that includes them, or enablement for the org. Note: `PermissionSet` describe also won't show `PermissionsRevAgenticApi*` fields in that case.
3. Check for an existing ECA with the same name:
   ```bash
   sf data query --target-org {{ORG_ALIAS}} --json -q "SELECT Id, DeveloperName, MasterLabel FROM ExternalClientApplication WHERE DeveloperName = 'H360_RevCloud_MCP'"
   ```
   If a record exists, ask the user whether to reuse it (skip Phase 1) or redeploy over it.
4. Find the users:
   ```bash
   sf data query --target-org {{ORG_ALIAS}} --json -q "SELECT Id, Name, Username, Profile.Name FROM User WHERE IsActive = true AND UserType = 'Standard' AND Profile.Name IN ('RLM Sales Representative','System Administrator')"
   ```
   Confirm `{{SALES_REP_USERNAME}}` and `{{ADMIN_USERNAME}}` with the user.

## Phase 1: Deploy the External Client App (agent)

Replace `{{CONTACT_EMAIL}}` in `externalClientApps/H360_RevCloud_MCP.eca-meta.xml`. Deploy all four ECA components **together** in one deploy, because the global OAuth settings and policies depend on the OAuth settings:

```bash
sf project deploy start \
  --source-dir force-app/main/default/externalClientApps \
  --source-dir force-app/main/default/extlClntAppOauthSettings \
  --source-dir force-app/main/default/extlClntAppGlobalOauthSets \
  --source-dir force-app/main/default/extlClntAppOauthPolicies \
  --target-org {{ORG_ALIAS}} --ignore-warnings --json
```

Components and key values:
| File | Key settings |
|---|---|
| `H360_RevCloud_MCP.eca-meta.xml` | `distributionState=Local`, label `H360 RevCloud MCP` |
| `H360_RevCloud_MCP_oauth.ecaOauth-meta.xml` | scopes `Api,RefreshToken,OfflineAccess,MCP,SFApiPlatform` |
| `H360_RevCloud_MCP_glbloauth.ecaGlblOauth-meta.xml` | callback `https://claude.ai/api/mcp/auth_callback`, `isPkceRequired=true`, `isConsumerSecretOptional=true`, `isSecretRequiredForRefreshToken=false` |
| `H360_RevCloud_MCP_oauthPlcy.ecaOauthPlcy-meta.xml` | `permittedUsersPolicyType=AllSelfAuthorized`, `ipRelaxationPolicyType=Enforce`, `refreshTokenPolicyType=Infinite` |

Notes from validation:
- Scope tokens use ECA names, not OAuth strings. `SFAP` is **invalid**, and the MCP scope is `MCP`. Valid tokens on API 65 include: Api, RefreshToken, OfflineAccess, MCP, SFApiPlatform, EinsteinGPT, Web, OpenID, Full, Chatbot, CDP*.
- If the OAuth settings component fails, the global OAuth settings and policies also fail with "doesn't have a valid OAuth settings configuration". Fix the scopes first.
- If the desktop client uses a different callback URL, change `callbackUrl` before deploying.

Verify:
```bash
sf data query --target-org {{ORG_ALIAS}} --json -q "SELECT Id, DeveloperName FROM ExternalClientApplication WHERE DeveloperName = 'H360_RevCloud_MCP'"
```

## Phase 2: Permission sets and assignments (agent)

```bash
sf project deploy start --source-dir force-app/main/default/permissionsets --target-org {{ORG_ALIAS}} --json
sf org assign permset --name Rev_Agentic_API_Access --on-behalf-of {{SALES_REP_USERNAME}} --on-behalf-of {{ADMIN_USERNAME}} --target-org {{ORG_ALIAS}}
sf org assign permset --name Rev_Agentic_API_Admin --on-behalf-of {{ADMIN_USERNAME}} --target-org {{ORG_ALIAS}}
```

| Permission set | System permission | Assign to | Unlocks |
|---|---|---|---|
| Rev Agentic API Access | Access Revenue Cloud Agentic APIs (`RevAgenticApiAccess`) | Sales rep + admin | Quotes, orders, approvals, assets |
| Rev Agentic API Admin | Administer Revenue Cloud Agentic APIs (`RevAgenticApiAdminAccess`) | Admin | Catalog import |

System Administrator does **not** include these permissions. Without them, users get "You don't have permission to take this action. Please contact your Salesforce admin."

Verify:
```bash
sf data query --target-org {{ORG_ALIAS}} --json -q "SELECT Assignee.Username, PermissionSet.Name FROM PermissionSetAssignment WHERE PermissionSet.Name IN ('Rev_Agentic_API_Access','Rev_Agentic_API_Admin')"
```

## Phase 3: Manual steps (human, about 5 minutes)

`manual-steps.md` is a **standalone, fully manual guide**. It covers Phases 1–4 through Setup UI clicks, for people who don't use this recipe. When this recipe has already run Phases 1–2, the human only needs Parts 1.4, 3 and 4 of that guide. Summary:
1. Setup → **External Client App Manager** → *H360 RevCloud MCP* → **Settings** → **OAuth Settings** → copy the **Consumer Key**. Confirm the callback URL list includes `https://claude.ai/api/mcp/auth_callback`.
2. Desktop client → **Settings → Connectors → Add custom connector**: Name `{{CONNECTOR_NAME}}`, URL `{{MCP_ENDPOINT}}`, **Sign in now**, **Use your own OAuth client**, paste the Consumer Key as the OAuth client ID, leave the secret blank, and don't change headers or Advanced. Save.
3. **Connect** → sign in at `https://{{MY_DOMAIN}}` in the org that owns the ECA, as the test user → **Allow**.
4. New chat → turn the connector on.

## Phase 4: Verification (human)

| # | Prompt (user) | Good result |
|---|---|---|
| 1 | What accounts are in the org? | Lists accounts. If it fails, the connector isn't working, so recheck Phase 3. |
| 2 | Create a quote for {{ACCOUNT_NAME}} with 1 {{PRODUCT_NAME}} | Asks for a quote name, shows a preview, waits for confirmation (sales rep user). |
| 3 | [attach CSV] Import this catalog | Shows an upload proposal and waits for confirmation (admin user only). |

## Troubleshooting
| Symptom | Cause | Fix |
|---|---|---|
| `OAUTH_AUTHORIZATION_BLOCKED` – Cross-org OAuth flows are not supported | Signed in to a different org than the one that owns the ECA | Use this org's Consumer Key, sign in via `https://{{MY_DOMAIN}}`, use an incognito window |
| `redirect_uri_mismatch` | Callback URL missing on the ECA | Add the client's callback URL in the ECA OAuth settings |
| Connector missing in the desktop client | Not saved, or app not restarted | Re-add the connector, then quit and reopen the client |
| `mcp-remote: fetch failed` | Local connector lost its connection | Retry, then restart the client. Check whether a write already happened before retrying it |
| "You don't have permission to take this action…" | Missing the Rev Agentic permission set, or signed in as a different user | Assign the permission sets (Phase 2), reconnect, start a new chat |
| "This feature is not currently enabled for this user" | Feature or permission not yet active | Recheck Phase 0 gate and Phase 2, reconnect, retry |
| Deploy: `Unknown user permission: RevAgenticApiAccess` | Org doesn't have Revenue Cloud agentic APIs | Stop. The org needs enablement or a template that includes them |
| Deploy: `problem with your scope(s)` | Invalid ECA scope token | Use the tokens listed in the error message (e.g. `MCP`, not `SFAP`) |
