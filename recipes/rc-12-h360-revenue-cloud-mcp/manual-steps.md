# Manual Setup: Enable the Headless 360 Revenue Cloud MCP (QuantumBit Org)

Complete, standalone instructions you can follow entirely in Salesforce Setup and your desktop MCP client, with no automation required.

**Time:** about 20 minutes. **Assumes:** a QuantumBit (Revenue Cloud Advanced template) org with Headless 360 and the Revenue Cloud agentic APIs already enabled, and that you can sign in as a System Administrator.

**You'll set up, in order:**
1. An External Client App (the OAuth client the desktop app signs in with)
2. Two permission sets for the Revenue Cloud agentic APIs, assigned to your users
3. A custom connector in your desktop client
4. A quick test

---

## Part 1: Create the External Client App

> The app must live in the **same org** you'll sign in to. Signing in to a different org causes `OAUTH_AUTHORIZATION_BLOCKED`.

### 1.1 Basic information
1. Sign in to your org as an admin → **Setup** (gear icon).
2. In Quick Find, type **External Client App Manager** → open it → click **New External Client App**.
3. Fill in:
   - **External Client App Name:** `H360 RevCloud MCP`
   - **API Name:** `H360_RevCloud_MCP` (fills in automatically)
   - **Contact Email:** your admin email
   - **Distribution State:** `Local`

### 1.2 OAuth settings
1. Expand **API (Enable OAuth Settings)** and check **Enable OAuth**.
2. **Callback URL:** `https://claude.ai/api/mcp/auth_callback`. If your desktop client uses a different OAuth callback, use that one instead, or add both on separate lines.
3. **OAuth Scopes:** move these to *Selected OAuth Scopes*:
   - **Access Salesforce hosted MCP servers (mcp_api)**
   - **Manage user data via APIs (api)**
   - **Perform requests at any time (refresh_token, offline_access)**
   - **Access the Salesforce API Platform (sfap_api)**
4. **Flow Enablement:** leave the defaults (Authorization Code flow). Don't enable Client Credentials, Device or Token Exchange flows.
5. **Security:**
   - ✅ **Require Proof Key for Code Exchange (PKCE) extension for Supported Authorization Flows**
   - ⬜ **Require secret for Web Server Flow**: uncheck it, so the desktop client only needs the Consumer Key
   - ⬜ **Require secret for Refresh Token Flow**: uncheck it
6. Click **Create**.

### 1.3 Policies
1. On the new app, open the **Policies** tab → **Edit**.
2. Expand **OAuth Policies** and set:
   - **Permitted Users:** `All users can self-authorize`
   - **IP Relaxation:** `Enforce IP restrictions`
   - **Refresh Token Policy:** `Refresh token is valid until revoked`
3. Click **Save**.

### 1.4 Copy the Consumer Key
1. Open the **Settings** tab → **OAuth Settings** → **Consumer Key and Secret**, then verify your identity if prompted.
2. Copy the **Consumer Key** and keep it for Part 3. You don't need the Consumer Secret.
3. Confirm the **Callback URL** shows `https://claude.ai/api/mcp/auth_callback`.

> New apps can take **up to 10 minutes** before sign-in works. If you finish Part 2 first, that's usually enough time.

---

## Part 2: Permission sets and assignments

The Revenue Cloud MCP checks two system permissions. **System Administrator does not include them**, and they aren't in any out-of-the-box permission set. Without them, users see *"You don't have permission to take this action. Please contact your Salesforce admin."*

| Permission | Needed for |
|---|---|
| Access Revenue Cloud Agentic APIs | Quotes, orders, approvals, assets (amend / renew / cancel) |
| Administer Revenue Cloud Agentic APIs | Catalog import |

### 2.1 Rev Agentic API Access
1. Setup → Quick Find **Permission Sets** → **New**.
2. **Label:** `Rev Agentic API Access` (API name `Rev_Agentic_API_Access`). **License:** `--None--` → **Save**.
3. Click **System Permissions** → **Edit** → check **Access Revenue Cloud Agentic APIs** → **Save**. Confirm any dependent permissions it asks for.
4. Click **Manage Assignments** → **Add Assignment** → select your **sales rep** user (QuantumBit: the *RLM Sales Representative* user) **and** your **admin** user → **Next** → **Assign**.

### 2.2 Rev Agentic API Admin
1. Permission Sets → **New** → **Label:** `Rev Agentic API Admin`. **License:** `--None--` → **Save**.
2. **System Permissions** → **Edit** → check **Administer Revenue Cloud Agentic APIs** → **Save**.
3. **Manage Assignments** → **Add Assignment** → select your **admin** user only → **Next** → **Assign**.

> **Can't find the permissions?** If searching *Agentic* in System Permissions finds nothing, the org doesn't have the Revenue Cloud agentic APIs enabled yet. Stop here and get the org enabled, or use a template org that includes them.

| User | Role | Use for | Permission sets |
|---|---|---|---|
| Sales rep | RLM Sales Representative | Quotes, orders, approvals, amend / renew / cancel | Rev Agentic API Access |
| Admin | System Administrator / Product & Pricing Admin | Catalog import | Rev Agentic API Access + Rev Agentic API Admin |

---

## Part 3: Add the custom connector in your desktop client

1. Open the desktop client → **Settings → Connectors** → **Add custom connector**. If you don't see it, your workspace admin has disabled custom connectors.
2. **Name:** include your org, e.g. `H360-QuantumBit-Connector`.
3. **URL:** your org's H360 Revenue Cloud MCP endpoint, e.g. `https://api.salesforce.com/platform/mcp/v1/<org>/platform/<connector-name>`.
4. **Authentication:** select **Sign in now**.
5. **OAuth client:** select **Use your own OAuth client** → paste the **Consumer Key** from step 1.4 into **OAuth client ID**.
6. **OAuth client secret:** leave it blank, since the app doesn't require a secret.
7. Don't change **Request headers** or **Advanced** → **Save**.
8. Click **Connect**. A browser opens, so sign in via your org's **My Domain** URL (an incognito window helps) as the user you'll test with → **Allow**.
   - Sales rep for quotes and orders
   - Admin for catalog import
9. Open a **new chat** and turn the connector on from the connectors menu.

---

## Part 4: Test it

| # | Ask | Good result |
|---|---|---|
| 1 | What accounts are in the org? | Lists accounts. If this fails, recheck Parts 1 and 3. |
| 2 | Create a quote for *[account]* with 1 *[product]* | Asks for a quote name, shows a preview, waits for your yes |
| 3 | *[attach CSV]* Import this catalog | Shows an upload proposal and waits for confirmation (admin only) |

---

## Troubleshooting
| You see | Cause | Fix |
|---|---|---|
| `OAUTH_AUTHORIZATION_BLOCKED`: Cross-org OAuth flows are not supported | Signed in to a different org than the one that owns the app | Use this org's Consumer Key, sign in via its My Domain URL, use incognito |
| `redirect_uri_mismatch` | Callback URL doesn't match | Add the client's callback URL in the app's OAuth settings (step 1.2) |
| Sign-in fails right after creating the app | App changes still propagating | Wait up to 10 minutes and retry |
| Connector missing in the desktop client | Not saved, or app not restarted | Re-save it, then quit and reopen the client |
| `mcp-remote: fetch failed` | Connection dropped | Retry, then restart the client. Check whether a write already went through before retrying |
| "You don't have permission to take this action…" | Missing permission set, or signed in as a different user | Recheck Part 2, reconnect, start a new chat |
| "This feature is not currently enabled for this user" | Feature or permission not active for that user yet | Recheck Part 2, reconnect, retry |
