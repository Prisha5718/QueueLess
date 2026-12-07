# Windows verification against Supabase

These instructions are for Windows PowerShell 5.1, Python 3.11.9 and Node 24.19.0. Use the existing QueueLess development project in Supabase. The owner has already confirmed that Windows can reach the Session pooler on port 5432. A verified TLS connection and successful query are still required. Keep credentials out of commands typed literally, files, GitHub, screenshots and chat. Do not enable terminal transcription or screen sharing while entering them.

## 1. Check out the feature branch

In a private Windows PowerShell window:

```powershell
git clone https://github.com/Prisha5718/QueueLess.git
Set-Location QueueLess
git switch --track origin/feature/milestone-3-database-persistence
Set-Location backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If you already have a clean QueueLess clone, open it, run `git fetch origin` and switch to the feature branch. Use the virtual environment's Python directly to avoid invoking activation scripts.

## 2. Provide the credential and trust root locally

In Supabase, open **Connect** and keep the **Session pooler** URI for the project. Preserve the pooler username, exact hostname, port, and database name. In the project database settings, obtain the CA certificate or trust chain Supabase specifies for the Session pooler. Save the PEM outside the repository and pass its local path. If the downloaded root is unsuitable for the pooler, use the provider-documented CA chain for that hostname and keep verification enabled.

```powershell
$secret = Read-Host 'Paste the completed Session pooler URI' -AsSecureString
$env:QLS_DATABASE_URL = [System.Net.NetworkCredential]::new('', $secret).Password
$secret.Dispose()
Remove-Variable secret
$env:QLS_DATABASE_ROOT_CERT = Read-Host 'Enter the full path to the trusted PEM CA file'
.\.venv\Scripts\python.exe -m app.db check
```

The URI password must be percent-encoded once. For example, a literal `@` in a password becomes `%40`, and a literal `%` becomes `%25`. If you have the unfilled URI template and raw password, use this in place of the first four lines above. Paste the nonsecret template with literal `[YOUR-PASSWORD]` and use the masked prompt for the raw password.

```powershell
$template = Read-Host 'Paste the Session pooler URI template with [YOUR-PASSWORD]'
$secret = Read-Host 'Enter the database password' -AsSecureString
$encoded = [System.Uri]::EscapeDataString([System.Net.NetworkCredential]::new('', $secret).Password)
$env:QLS_DATABASE_URL = $template.Replace('[YOUR-PASSWORD]', $encoded)
$secret.Dispose()
Remove-Variable secret, encoded, template
```

A successful check prints only `PostgreSQL connection verified.` The shell holds the credential for its child processes. An unsuccessful check calls for confirming the URI, CA path and hostname locally. Keep TLS verification enabled.

## 3. Run the integration tests in isolated schemas

Run this step only after approving temporary test schema creation and cleanup on the selected database. Use a disposable PostgreSQL database or the approved QueueLess development project. The suite uses a separate explicitly assigned variable and creates random `queueless_test_<uuid>` schemas. Its fixture removes only its own schema in teardown. It never truncates or resets the `queueless` schema.

```powershell
$env:QLS_TEST_DATABASE_URL = $env:QLS_DATABASE_URL
.\.venv\Scripts\python.exe -m pytest -m postgres
Remove-Item Env:QLS_TEST_DATABASE_URL
```

If interrupted, verify the exact UUID-suffixed schema from the test run before asking the database owner to remove it. Avoid blanket schema cleanup. The suite verifies migrations, privacy, seed repeatability, lifecycle, branch and organization scope, database races, rollback and retrieval from a fresh Python process.

## 4. Apply the demo migration and seed with owner approval

Confirm that the development project is selected. Keep `queueless` out of the Supabase Data API exposed schemas. These two commands create and populate the private application schema:

```powershell
.\.venv\Scripts\python.exe -m app.db migrate
.\.venv\Scripts\python.exe -m app.db seed
$env:QLS_STORAGE_MODE = 'postgres'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

Open a second PowerShell window at the repository root:

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

The frontend stays on port 3000 and proxies the API to port 8010. Use `http://localhost:3000/simulator` in your Windows browser. Join a fictional service, retain the browser tab, and use the operator controls to call and start the token. Stop the backend with **Ctrl+C** and start it again with the same Uvicorn command in the same PowerShell window. Select **Refresh simulator**. Verify that the token, counter assignment and recent events are retained, then complete the session. Repeat with the salon demo if desired. Use the feature's normal cancellation and completion controls for active demo tokens. Historical demo records remain in the development schema for verification.

## 5. Clear the temporary environment

Stop the backend and clear the variables in its PowerShell window, then close the terminal:

```powershell
Remove-Item Env:QLS_DATABASE_URL, Env:QLS_DATABASE_ROOT_CERT, Env:QLS_STORAGE_MODE, Env:QLS_TEST_DATABASE_URL -ErrorAction SilentlyContinue
```

Report only test outcomes or a redacted error. Keep passwords and URIs in your password manager.
