# Render docs/*.mmd to PNG via Kroki (no local Chrome required).
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pairs = @(
    @("docs/architecture.mmd", "docs/architecture.png"),
    @("docs/agent_graph_conceptual.mmd", "docs/agent_graph_concept.png")
)
foreach ($pair in $pairs) {
    $src = Join-Path $root $pair[0]
    $dst = Join-Path $root $pair[1]
    $body = Get-Content -Raw -Encoding UTF8 $src
    Invoke-RestMethod -Uri "https://kroki.io/mermaid/png" -Method Post -Body $body -ContentType "text/plain" -OutFile $dst
    Write-Host "wrote=$dst"
}