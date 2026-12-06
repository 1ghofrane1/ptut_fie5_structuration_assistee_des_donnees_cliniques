$ErrorActionPreference = 'Stop'
$base = 'http://localhost:8090/fhir'
$canonical = 'http://hl7.org/fhir/StructureDefinition/MedicationRequest'
$filter = 'url=' + [uri]::EscapeDataString($canonical) + '&version=4.0.1'
$headers = @{ Accept = 'application/fhir+json' }
$existing = Invoke-RestMethod -Uri "$base/StructureDefinition?$filter" -Headers $headers
if ($existing.entry.Count -gt 0) {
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
$headers['If-None-Exist'] = $filter
Invoke-RestMethod -Method Post -Uri "$base/StructureDefinition" -Headers $headers -ContentType 'application/fhir+json; charset=UTF-8' -Body ([Text.Encoding]::UTF8.GetBytes($file.Content)) | Out-Null
Write-Output 'Definition officielle MedicationRequest R4 disponible dans HAPI.'

