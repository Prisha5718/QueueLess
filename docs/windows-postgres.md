# Windows verification against Supabase

These instructions are for Windows PowerShell 5.1, Python 3.11.9 and Node 24.19.0. Use the existing QueueLess development project in Supabase. The project owner verified this procedure with the Mumbai Session pooler using native Windows ARM64, verified TLS, and the separately stored `prod-ca-2021.crt` trust root. Start each new setup with the connection check. Keep credentials out of commands typed literally, files, GitHub, screenshots and chat. Do not enable terminal transcription or screen sharing while entering them.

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

If you already have a clean QueueLess clone, open it, run `git fetch origin` and switch to the feature branch. Use the virtual environment's Python directly to avoid invoking activation scripts. On native Windows ARM64, follow the client library steps below before using Psycopg.

### Windows ARM64

On native ARM64 CPython, the requirements file installs plain Psycopg 3. Its Python implementation loads a native `libpq.dll` and its dependent DLLs at import time. PyPI currently has a CPython 3.11 Windows x64 bundled wheel and no Windows ARM64 bundled wheel for the pinned release. The native steps below use the MSYS2 CLANGARM64 PostgreSQL package as the client library provider. QueueLess does not use its database server.

1. On Windows 11 ARM64, install the [official MSYS2 ARM64 build](https://www.msys2.org/) to `C:\msys64`, or adjust the paths below to match your installation. Open the **MSYS2 CLANGARM64** terminal from the Start menu.
2. In that MSYS2 terminal, run the commands below. If the update asks you to close the terminal, reopen **CLANGARM64** and repeat `pacman -Syu` before installing PostgreSQL.

```sh
pacman -Syu
pacman -S --needed mingw-w64-clang-aarch64-postgresql
```

3. Return to **Windows PowerShell 5.1**, in the repository's `backend` directory. Reuse the existing virtual environment. The PATH override is limited to this PowerShell session. Keep this session for future backend commands that use the native driver.

```powershell
git pull --ff-only
if ($LASTEXITCODE -ne 0) { throw 'Could not update the feature branch' }
$Python = '.\.venv\Scripts\python.exe'
$LibpqBin = 'C:\msys64\clangarm64\bin'
if (-not (Test-Path (Join-Path $LibpqBin 'libpq.dll'))) { throw "ARM64 libpq.dll is missing from $LibpqBin" }
$env:Path = "$LibpqBin;$env:Path"
$env:PSYCOPG_IMPL = 'python'
& $Python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
& $Python -c "import sysconfig; from psycopg import pq; print(sysconfig.get_platform(), pq.__impl__, pq.version())"
```

The expected import output begins with `win-arm64 python` and ends with a numeric libpq version. This confirms that Python can load the native DLL without contacting Supabase. Stop here if import fails. Keep the matching CLANGARM64 DLLs together in their package directory. The project owner successfully installed the dependencies and verified the native import. Repeat the import check when configuring another virtual environment.

If the existing virtual environment is missing or points at a different architecture, create a separate one with your verified native Python. Replace the `$Python` assignment above with the new interpreter path.

```powershell
py -3.11 -c "import sysconfig; assert sysconfig.get_platform() == 'win-arm64'; print(sysconfig.get_platform())"
if ($LASTEXITCODE -ne 0) { throw 'Choose your native ARM64 Python 3.11 executable first' }
py -3.11 -m venv .venv-arm64
$Python = '.\.venv-arm64\Scripts\python.exe'
```

#### x64 fallback

If the native client package or DLL loading blocks progress, install the **Windows installer (64-bit)** from the [CPython 3.11.9 release page](https://www.python.org/downloads/release/python-3119/). That installer is x64. Create a separate virtual environment using the full path of that interpreter and keep the ARM64 environment for later. Use a fresh PowerShell window to avoid the native PATH override.

```powershell
$X64Python = Read-Host 'Enter the full path to the x64 python.exe'
& $X64Python -c "import sysconfig; assert sysconfig.get_platform() == 'win-amd64'; print(sysconfig.get_platform())"
if ($LASTEXITCODE -ne 0) { throw 'The selected interpreter is not x64' }
& $X64Python -m venv .venv-x64
$Python = '.\.venv-x64\Scripts\python.exe'
& $Python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }
& $Python -m pip install --only-binary=:all: 'psycopg[binary]==3.3.3'
if ($LASTEXITCODE -ne 0) { throw 'Bundled Psycopg installation failed' }
& $Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dependency check failed' }
& $Python -c "import sysconfig; from psycopg import pq; print(sysconfig.get_platform(), pq.__impl__, pq.version())"
```

Expect `win-amd64 binary` followed by the bundled libpq version. The explicit binary install covers emulated environments where Python's machine marker can reflect the host instead of its wheel platform. Substitute the selected `$Python` for the default virtual environment interpreter in later commands.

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

## Milestone 4 Auth setup

After the secure PostgreSQL connection check, follow [owner Auth setup](authentication.md#owner-setup-and-live-verification) for signing-mode selection, public browser configuration, migration 0002 and administrator provisioning. Reinstall Python dependencies in the existing environment and run `npm.cmd ci` after updating Milestone 4.
