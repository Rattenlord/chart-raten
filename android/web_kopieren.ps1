# Kopiert die Web-Dateien aus dem Elternordner nach app/src/main/assets (nicht doppelt pflegen).
$ErrorActionPreference = 'Stop'
$wurzel = Split-Path -Parent $PSScriptRoot
$ziel = Join-Path $PSScriptRoot 'app\src\main\assets'
New-Item -ItemType Directory -Force $ziel | Out-Null
foreach ($d in 'index.html','manifest.json','sw.js','icon-192.png','icon-512.png') {
    Copy-Item (Join-Path $wurzel $d) $ziel -Force
}
Copy-Item (Join-Path $wurzel 'data') $ziel -Recurse -Force
