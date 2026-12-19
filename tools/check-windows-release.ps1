$ErrorActionPreference = "Stop"
python -B -m unittest discover -s tools -p test_local_release_verify.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$output = Join-Path $env:RUNNER_TEMP ("katana-resvg-local-release-" + [Guid]::NewGuid())
& "$env:GITHUB_WORKSPACE/tools/local-release-verify.ps1" -OutputDirectory $output
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$runs = @(Get-ChildItem -LiteralPath $output -Directory -Filter "run-*")
if ($runs.Count -ne 1) { throw "missing verification run" }
$data = Get-Content -Raw (Join-Path $runs[0].FullName "targets.json") | ConvertFrom-Json
if ($data.status -ne "staged" -or $data.targets.main.path -eq $data.targets.thumbnailer.path) {
  throw "missing staged output or identical targets"
}
foreach ($entry in @($data.targets.main, $data.targets.thumbnailer)) {
  if ($entry.bytes -le 0 -or (Test-Path -LiteralPath $entry.path)) { throw "invalid target cleanup" }
}
$stage = Join-Path $runs[0].FullName "artifacts"
$required = @("resvg.exe", "usvg.exe", "server.dll", "resvg-explorer-extension.exe")
foreach ($name in $required) {
  if (-not (Test-Path (Join-Path $stage $name))) { throw "missing staged artifact: $name" }
}
