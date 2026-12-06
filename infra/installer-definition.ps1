$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8090/fhir'
$canonical = 'http://hl7.org/fhir/StructureDefinition/MedicationRequest'
$filter = 'url=' + [uri]::EscapeDataString($canonical)
$headers = @{ Accept = 'application/fhir+json' }
$existing = Invoke-RestMethod -Uri "$base/StructureDefinition?$filter" -Headers $headers
if ($existing.entry.resource | Where-Object { $_.url -eq $canonical -and $_.version -eq '4.0.1' }) {
    Write-Output 'Definition MedicationRequest R4 deja disponible.'
    return
}
$source = 'https://hl7.org/fhir/R4/medicationrequest.profile.json'
$file = Invoke-WebRequest -UseBasicParsing -Uri $source
$definition = $file.Content | ConvertFrom-Json
if ($definition.resourceType -ne 'StructureDefinition' -or
    $definition.url -ne $canonical -or $definition.version -ne '4.0.1' -or
    $definition.fhirVersion -ne '4.0.1' -or -not $definition.snapshot.element) {
    throw 'La definition recue ne correspond pas a MedicationRequest R4.'
}
# Enregistrer la définition officielle sous un identifiant stable.
Invoke-RestMethod -Method Put `
    -Uri "$base/StructureDefinition/MedicationRequest" `
    -Headers $headers `
    -ContentType 'application/fhir+json; charset=UTF-8' `
    -Body ([Text.Encoding]::UTF8.GetBytes($file.Content)) | Out-Null

# Vérifier que HAPI la retrouve par son URL canonique et sa version.
$controle = Invoke-RestMethod -Uri "$base/StructureDefinition?$filter" -Headers $headers
$profil = $controle.entry.resource | Where-Object {
    $_.url -eq $canonical -and $_.version -eq '4.0.1'
}

if (-not $profil) {
    throw "HAPI a accepté l'enregistrement, mais la recherche du profil MedicationRequest 4.0.1 reste vide."
}

Write-Output "Profil MedicationRequest 4.0.1 retrouvé dans HAPI : $($profil.id)"

