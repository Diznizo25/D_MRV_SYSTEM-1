<# start-server.ps1 - helper to start uvicorn for local development #>
<#
	start-server.ps1

	Usage:
		.\start-server.ps1            # starts server without reload
		.\start-server.ps1 -Reload   # starts server with --reload (auto-restart)

	What this script does:
	- optionally activates a local venv if one exists (.venv, venv, env)
	- sets a few demo environment variables (unset or override here if needed)
	- finds Python (python or py) and runs `uvicorn app:app`
#>

param(
	[switch]$Reload
)

Write-Output "--- start-server.ps1 ---"

# Try to activate a virtual environment if present (PowerShell Activate script)
$venvCandidates = @(".\.venv\Scripts\Activate.ps1", ".\venv\Scripts\Activate.ps1", ".\env\Scripts\Activate.ps1")
$venvActivated = $false
foreach ($cand in $venvCandidates) {
	if (Test-Path $cand) {
		Write-Output "Activating virtual environment: $cand"
		try { . $cand; $venvActivated = $true; break } catch { Write-Warning "Failed to activate venv: $_" }
	}
}

# --- Environment variables (edit as needed) ---
# Examples (uncomment and set real secrets only when required):
# $env:SENTINELHUB_CLIENT_ID = "<your-client-id>"
# $env:SENTINELHUB_CLIENT_SECRET = "<your-secret>"
# $env:HUGGINGFACE_API_TOKEN = "<token>"

# Demo feature toggles (safe defaults for local testing)
# Set required environment variables for demo (edit secrets as needed)


Write-Output "Environment variables configured (demo toggles set). venv activated: $venvActivated"

# Locate Python executable
$pythonCmd = $null
try { $pythonCmd = (Get-Command python -ErrorAction SilentlyContinue).Source } catch {}
if (-not $pythonCmd) {
	try { $pythonCmd = (Get-Command py -ErrorAction SilentlyContinue).Source } catch {}
}
if (-not $pythonCmd) {
	Write-Error "Python executable not found in PATH. Please install Python or activate a virtual environment.";
	exit 1
}

# Build uvicorn args
$bindHost = '127.0.0.1'
$port = 8000
$uvicornModule = 'uvicorn'

# Prepare reload flag
$reloadArg = @()
if ($Reload) { $reloadArg += '--reload' }

Write-Output "Starting Uvicorn server on ${bindHost}:${port} (reload=$Reload) using: $pythonCmd"

# Check that uvicorn module is importable (quick check)
try {
	& $pythonCmd -c "import $uvicornModule; print('$uvicornModule OK')" 2>$null | Out-Null
} catch {
	Write-Warning "Uvicorn module not available in the selected Python environment. You can install it with: $pythonCmd -m pip install uvicorn[standard]"
}

# Build argument array to avoid quoting/interpolation issues
$args = @('-m', 'uvicorn', 'app:app', '--host', $bindHost, '--port', $port.ToString())
if ($reloadArg.Count -gt 0) { $args += $reloadArg }

Write-Output "Running: $pythonCmd $($args -join ' ')"

# Execute uvicorn in this terminal so logs are visible
try {
	& $pythonCmd @args
} catch {
	Write-Error "Failed to start uvicorn: $_"
	exit 2
}
