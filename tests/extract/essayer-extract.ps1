param(
    [string]$Reponse = (Join-Path $env:USERPROFILE 'Downloads/prescriptions-relues.json')
)

$ErrorActionPreference = 'Stop'
# Depuis tests/extract, on reutilise le questionnaire du test de pre-remplissage.
$formulaire = Join-Path $PSScriptRoot '../populate/questionnaire.json'
$q = Get-Content -Raw -Encoding UTF8 -LiteralPath $formulaire | ConvertFrom-Json
$r = Get-Content -Raw -Encoding UTF8 -LiteralPath $Reponse | ConvertFrom-Json
if ($r.resourceType -ne 'QuestionnaireResponse' -or $r.status -ne 'completed' -or
    $r.questionnaire -ne ($q.url + '|' + $q.version)) {
    throw 'Choisir la reponse relue et validee avec la meme version du questionnaire.'
}

$requete = @{
    resourceType = 'Parameters'
    parameter = @(
        @{ name = 'questionnaire-response'; resource = $r }
        @{ name = 'questionnaire'; resource = $q }
    )
} | ConvertTo-Json -Depth 60

$url = 'http://localhost:8090/fhir/QuestionnaireResponse/$extract'
$resultat = Invoke-RestMethod -Method Post -Uri $url -Headers @{Accept='application/fhir+json'} -ContentType 'application/fhir+json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($requete))
if ($resultat.resourceType -ne 'Bundle') {
    $resultat | ConvertTo-Json -Depth 60
    throw 'La reponse de HAPI doit etre un Bundle.'
}
$prescriptions = @($resultat.entry | Where-Object { $_.resource.resourceType -eq 'MedicationRequest' })
Write-Output ("Type du Bundle : " + $resultat.type)
Write-Output ("Nombre de prescriptions extraites : " + $prescriptions.Count)
if ($prescriptions.Count -ne 2) { throw 'Deux prescriptions attendues pour ce cas de test.' }
$attendu = @{}
foreach ($groupe in @($r.item | Where-Object linkId -eq 'prescription')) {
    $nom = ($groupe.item | Where-Object linkId -eq 'produit').answer.valueString
    $duree = ($groupe.item | Where-Object linkId -eq 'duree-jours').answer.valueQuantity
    if (-not $nom -or $attendu.ContainsKey($nom) -or $null -eq $duree.value -or $duree.code -ne 'd') {
        throw 'Verifier les noms et les durees en jours de la reponse relue.'
    }
    $attendu[$nom] = $duree.value
}
$ids = @()
$lignes = foreach ($entree in $prescriptions) {
    $rx = $entree.resource
    $nom = $rx.medicationCodeableConcept.text
    $duree = $rx.dosageInstruction[0].timing.repeat.boundsDuration
    $patient = ($rx.subject.reference -replace '^https?://.*/Patient/', 'Patient/')
    $sujetRelu = ($r.subject.reference -replace '^https?://.*/Patient/', 'Patient/')
    if (-not $nom -or -not $attendu.ContainsKey($nom) -or $null -eq $duree.value -or
        $duree.value -ne $attendu[$nom] -or $duree.code -ne 'd' -or
        $duree.system -ne 'http://unitsofmeasure.org' -or -not $patient -or $patient -ne $sujetRelu -or
        -not $rx.id -or $ids -contains $rx.id -or -not $rx.status -or -not $rx.intent) {
        throw "Prescription incoherente apres extraction : $nom"
    }
    $ids += $rx.id
    $attendu.Remove($nom)
    [pscustomobject]@{Produit=$nom; Jours=$duree.value; Patient=$patient}
}
if ($attendu.Count) { throw 'Une prescription relue manque dans le resultat.' }
$lignes | Format-Table -AutoSize
