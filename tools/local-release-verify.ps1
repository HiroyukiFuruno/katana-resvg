[CmdletBinding()]
param([Parameter(Mandatory = $true)][string] $OutputDirectory, [switch] $MetadataOnly)
$ErrorActionPreference = "Stop"
$arguments = @((Join-Path $PSScriptRoot "local_release_verify.py"), $OutputDirectory)
if ($MetadataOnly) { $arguments += "--metadata-only" }
& python @arguments
exit $LASTEXITCODE
