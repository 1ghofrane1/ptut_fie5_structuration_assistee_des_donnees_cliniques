param(
    [string]$Projet = 'D:\ptut_fie5_structuration_assistee_des_donnees_cliniques',
    [switch]$VerifierSeulement
)
$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8090/fhir'
$headers = @{ Accept = 'application/fhir+json'; 'Cache-Control' = 'no-cache' }
$canonical = 'http://hl7.org/fhir/StructureDefinition/MedicationRequest'
$test = Join-Path $Projet 'tests\populate\tester.ps1'
if (!(Test-Path -LiteralPath $test)) { throw "Projet introuvable : $Projet" }
$limite = (Get-Date).AddMinutes(4)
do {
    try {
        $meta = Invoke-RestMethod "$base/metadata" -Headers $headers -TimeoutSec 8
        if ($meta.resourceType -eq 'CapabilityStatement') { break }
    } catch {}
    if ((Get-Date) -ge $limite) { throw 'HAPI indisponible. Lancez : docker compose -f infra/compose.yaml up -d' }
    Start-Sleep -Seconds 3
} while ($true)

$uri = "$base/StructureDefinition?url=$([uri]::EscapeDataString($canonical))"
function Test-Profil {
    $resultat = Invoke-RestMethod $uri -Headers $headers -TimeoutSec 20
    return [bool]($resultat.entry.resource | Where-Object { $_.url -eq $canonical -and $_.version -eq '4.0.1' })
}
if (!(Test-Profil)) {
    $source = 'https://hl7.org/fhir/R4/medicationrequest.profile.json'
    $json = (Invoke-WebRequest -UseBasicParsing $source -TimeoutSec 60).Content
    $def = $json | ConvertFrom-Json
    if ($def.resourceType -ne 'StructureDefinition' -or $def.url -ne $canonical -or $def.version -ne '4.0.1' -or !$def.snapshot.element) {
        throw 'Definition MedicationRequest R4 inattendue.'
    }
    Invoke-RestMethod "$base/StructureDefinition/MedicationRequest" -Method Put -Headers $headers -ContentType 'application/fhir+json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json)) | Out-Null
    $limite = (Get-Date).AddMinutes(2)
    while (!(Test-Profil)) {
        if ((Get-Date) -ge $limite) { throw 'Definition enregistree mais toujours introuvable par URL dans HAPI.' }
        Start-Sleep -Seconds 3
    }
}

& $test -Base $base
if (!$VerifierSeulement) {
    Set-Location -LiteralPath $Projet
    py -m http.server 8000 --bind 127.0.0.1
}
