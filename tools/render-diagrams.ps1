param(
    [Parameter(Mandatory=$true)][string]$PlantUmlJar,
    [Parameter(Mandatory=$true)][string]$StructurizrCli
)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$architecture = Join-Path $projectRoot 'docs/4-architecture'
$renderTemp = Join-Path ([System.IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $renderTemp | Out-Null
& $StructurizrCli validate -workspace (Join-Path $architecture 'workspace.dsl')
if ($LASTEXITCODE -ne 0) { throw 'Structurizr validation failed' }
& $StructurizrCli export -workspace (Join-Path $architecture 'workspace.dsl') -format plantuml -output $renderTemp
if ($LASTEXITCODE -ne 0) { throw 'Structurizr export failed' }
$sources = @(Get-ChildItem -LiteralPath $renderTemp -Filter '*.puml' | Where-Object { $_.BaseName -notmatch '-key$' })
if ($sources.Count -ne 2) { throw 'Expected exactly two C4 views' }
foreach ($source in $sources) {
    & java -jar $PlantUmlJar -charset UTF-8 -tsvg -failfast2 $source.FullName
    if ($LASTEXITCODE -ne 0) { throw 'PlantUML C4 rendering failed' }
    $view = if ($source.BaseName -match 'containers') { 'containers' } elseif ($source.BaseName -match 'context') { 'context' } else { throw 'Unknown view' }
    Copy-Item -LiteralPath (Join-Path $renderTemp ($source.BaseName + '.svg')) -Destination (Join-Path $architecture ($view + '.svg'))
}
& java -jar $PlantUmlJar -charset UTF-8 -tsvg -failfast2 (Join-Path $projectRoot 'docs/1-requirements/use-case-diagram.puml')
if ($LASTEXITCODE -ne 0) { throw 'Use case rendering failed' }
Write-Output 'Generated use-case-diagram.svg, context.svg and containers.svg from their sources.'
Write-Output ('Intermediate exports: ' + $renderTemp)
