param(
    [switch]$LoadFrench,
    [string]$DbName = ""
)

$ErrorActionPreference = "Stop"
$RootDir = Split-Path -Parent $PSScriptRoot
Push-Location $RootDir

try {
    if (-not (Test-Path ".env")) {
        throw "Fichier .env introuvable. Copiez .env.example vers .env."
    }

    Get-Content ".env" | ForEach-Object {
        if ($_ -match '^\s*([^#][^=]+)=(.*)$') {
            [Environment]::SetEnvironmentVariable($matches[1].Trim(), $matches[2].Trim(), "Process")
        }
    }

    if (-not $DbName) {
        $DbName = if ($env:ODOO_DB_NAME) { $env:ODOO_DB_NAME } else { "upt_dev" }
    }
    $Port = if ($env:ODOO_PORT) { $env:ODOO_PORT } else { "8069" }

    docker compose up -d

    Write-Host "Attente que le conteneur upt_db soit healthy..."
    for ($i = 0; $i -lt 30; $i++) {
        $status = docker inspect -f '{{.State.Health.Status}}' upt_db 2>$null
        if ($status -eq "healthy") {
            Write-Host "Base PostgreSQL prête (healthy). Odoo disponible sur http://localhost:$Port."
            if ($LoadFrench) {
                Write-Host "Chargement de la langue française (fr_FR) sur $DbName..."
                docker compose exec -T odoo /entrypoint.sh odoo -d $DbName --load-language=fr_FR --stop-after-init
            }
            exit 0
        }
        Start-Sleep -Seconds 2
    }

    throw "Délai dépassé : upt_db n'est pas healthy."
} finally {
    Pop-Location
}
