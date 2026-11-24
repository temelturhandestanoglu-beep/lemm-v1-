# Run the shipped PowerShell expressions with an argument recorder at the native process boundary.
param([Parameter(Mandatory)][string]$Package)
$ErrorActionPreference = 'Stop'
$Package = (Resolve-Path -LiteralPath $Package).Path
if (Test-Path -LiteralPath (Join-Path $Package 'compat-model-tools/int4')) { throw 'Duplicate INT4 directory remains' }
$tokens = $null
$errors = $null
$ast = [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $Package 'installer/h024/assets.ps1'), [ref]$tokens, [ref]$errors)
if ($errors) { throw 'Invalid staged assets.ps1' }
$prepare = @($ast.FindAll({ param($node) $node -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $node.Name -ceq 'Prepare-H024Assets' }, $false))
if ($prepare.Count -ne 1) { throw 'INT4 installer entry point differs' }
$commands = @($prepare[0].Body.FindAll({ param($node) $node -is [System.Management.Automation.Language.CommandAst] -and $node.CommandElements[0].Extent.Text -ceq '$tool' }, $true))
if ($commands.Count -ne 1) { throw 'Native INT4 command missing or ambiguous' }
$working = Join-Path ([IO.Path]::GetTempPath()) ('v238 INT4 arguments ' + [guid]::NewGuid())
[void][IO.Directory]::CreateDirectory($working)
Push-Location -LiteralPath $working
try {
    $Stage = Join-Path $working 'Game stage with spaces'
    $modelsFound = @{'dlssnr.bin' = (Join-Path $working 'Models with spaces/classic.bin')}
    foreach ($name in @('$tool', '$derived')) {
        $assign = @($prepare[0].Body.FindAll({ param($node) $node -is [System.Management.Automation.Language.AssignmentStatementAst] -and $node.Left.Extent.Text -ceq $name }, $true))
        if ($assign.Count -ne 1) { throw "INT4 assignment missing or ambiguous: $name" }
        . ([scriptblock]::Create($assign[0].Extent.Text))
    }
    $identity = (Get-FileHash -LiteralPath $tool -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($identity -cne '4bb465b5c4faee4063ddaae69b9006eb6c6609c6f3c2cc865668f85e9ee71580') { throw 'INT4 executable changed' }
    $tool = { [PSCustomObject]@{Arguments = @($args); WorkingDirectory = (Get-Location).Path} }
    $observed = & ([scriptblock]::Create($commands[0].Extent.Text))
    $expected = @($modelsFound['dlssnr.bin'], (Join-Path $Package 'normal/dlssnr-amd/int4'), (Join-Path $Stage 'dlssnr-amd/dlssnr-int4.bin'))
    if ($observed.WorkingDirectory -cne $working -or $observed.Arguments.Count -ne 3) { throw 'INT4 process boundary differs' }
    for ($i = 0; $i -lt 3; $i++) {
        if ($observed.Arguments[$i] -cne $expected[$i]) { throw "INT4 argument $i differs" }
    }
    foreach ($name in @('settings.txt', 'vit', 'swin', 'shaders')) {
        if (-not (Test-Path -LiteralPath (Join-Path $observed.Arguments[1] $name))) { throw "Missing INT4 input: $name" }
    }
    [PSCustomObject]@{ Passed = $true; ExecutableSHA256 = $identity; PowerShellExpressionsExecuted = $true; NativeModelGenerationExecuted = $false; Observed = $observed } | ConvertTo-Json -Depth 4
} finally {
    Pop-Location
    [IO.Directory]::Delete($working)
}
