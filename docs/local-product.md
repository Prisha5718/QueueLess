# Run the QueueLess product locally on Windows ARM64

Use PowerShell 5.1, native ARM64 Python 3.11, the existing backend virtual environment, Node 24 and the existing MSYS2 CLANGARM64 PostgreSQL tools. The launcher checks for the Python interpreter, libpq, and the PostgreSQL server utilities in `C:\msys64\clangarm64\bin`. If the utilities or Psycopg are missing, see [Windows PostgreSQL prerequisites](windows-postgres.md). Close any existing local servers on ports 3000 and 8010.

From PowerShell, install dependencies only if the cloned checkout needs them.

~~~powershell
Set-Location "$HOME\QueueLess"
$env:Path = "C:\msys64\clangarm64\bin;$env:Path"
$env:PSYCOPG_IMPL = 'python'
Push-Location .\backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Pop-Location
Push-Location .\frontend
npm.cmd ci
Pop-Location
~~~

Then start the product.

~~~powershell
Set-Location "$HOME\QueueLess"
.\scripts\start-local.ps1
~~~

Open [the local website](http://127.0.0.1:3000/). The launcher creates a dedicated loopback cluster on port 55438 under `%LOCALAPPDATA%\QueueLess\product-local`, with a random SCRAM password stored in that Windows profile. Keep that directory private. It explicitly sets the database target, applies repository migrations, and runs the backend on port 8010. Application and database files persist between runs. Initial discovery is empty until you publish a business.

PowerShell applies your existing execution policy. If it blocks script files and you are permitted to run interactive commands on your machine, open the reviewed script in an editor and paste its contents into a PowerShell session as a function, enclosing the entire file in `function Start-QueueLessLocal { … }`. Keep the initial `param` block first and add `$PSScriptRoot = (Join-Path (Get-Location) 'scripts')` immediately after it while at the repository root. Call `Start-QueueLessLocal` or pass `-Action issue` or `-Action stop`. Follow any policy set by your administrator.

## Configure the local credential once per PowerShell session

Before launching, enter the case-sensitive local credential supplied in the project brief using a masked prompt. This sets an environment variable for the current PowerShell process and its children.

~~~powershell
$localCode = Read-Host 'Local business activation credential' -AsSecureString
$env:QLS_LOCAL_BUSINESS_CODE = ([System.Net.NetworkCredential]::new('', $localCode)).Password
.\scripts\start-local.ps1
~~~

You can alternatively set `QLS_LOCAL_BUSINESS_CODE` in the ignored `backend/.env` file. This is a local-only setting. Leave hosted and tracked configuration alone.

## Create a business, add an employee, and join its queue

1. Go to **Join as a Business**, open **Create account**, and enter a new business name, an employee name, a fictional email, a personal password and the configured local credential. The first account is the business owner. Local registration does not send email.
2. Open **Services & counters** and create a branch, service and counter. In **Settings**, set the business details, assign yourself to the counter, then publish the listing and enable public queue enrollment.
3. In **Staff**, create a one-time invitation for another employee’s email. In a separate browser or private window, use **Join as a Business** to register that employee with the same business name, their own email and password, and the invitation in the activation field. The shared local credential cannot join a business that already exists. Back in **Staff**, assign the employee a counter. Both accounts can now open the same business’s live queue.
4. In a separate browser session, use **Join as a Customer** to create an individual account, find the business, and join the service. From **Live queues**, call, start and complete the ticket. Observe the customer’s live ticket, notifications and history. The owner can check **Analytics**.
5. Stop the foreground frontend with Ctrl+C. The launcher stops its API process on exit. Clear the session credential and stop the dedicated PostgreSQL service when finished.

   ~~~powershell
   Remove-Item Env:\QLS_LOCAL_BUSINESS_CODE -ErrorAction SilentlyContinue
   .\scripts\start-local.ps1 -Action stop
   ~~~

The local identity provider signs short-lived tokens and persists password hashes in the dedicated database. Restarting the launcher rotates its signing key, so sign in again after restart. Production and staging reject a configured local-auth key. Email verification and password recovery use Supabase in hosted configurations. The owner previously verified the launcher on native Windows ARM64. The correction preserves the launcher and adds migration 0007, which was applied to an existing local database in Linux and still needs a run of the corrected build on Windows.
