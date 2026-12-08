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

## Create a business and join its queue

1. Choose **I’m a business operator**, then create an account with a fictional email and a unique local password. The loopback development provider completes local registration immediately.
2. In a second PowerShell window from the checkout root, issue an activation code for the email you entered.

   ~~~powershell
   .\scripts\start-local.ps1 -Action issue -Email 'owner@example.test'
   ~~~

3. Enter the code under **Set up your business**. The code is shown once by the CLI. Add a branch and its location, a service and its token prefix, and a counter that supports the service. Use **Assign myself to this counter** if you want to operate it using the owner account. Select **List business publicly** and **Accept public queue enrollment**, then save.
4. In a separate browser profile or private window, create a customer account with your own fictional email and password. Find the business, open its detail page, and join the service. In the business account, select **Operator** and call, start and complete the ticket. In the customer browser verify the token and history. In **Manage**, open analytics and verify one arrival and one completed token.
5. Stop the foreground frontend with Ctrl+C. The launcher stops its API process on exit. Stop the dedicated PostgreSQL service when you finish.

   ~~~powershell
   .\scripts\start-local.ps1 -Action stop
   ~~~

The local identity provider signs short-lived tokens and persists password hashes in the dedicated database. Restarting the launcher rotates its signing key, so sign in again after restart. Production and staging reject a configured local-auth key. Email verification and password recovery use Supabase in hosted configurations. The Windows procedure has been prepared for the stated toolchain and still needs a native PowerShell 5.1 run on the owner’s laptop.
