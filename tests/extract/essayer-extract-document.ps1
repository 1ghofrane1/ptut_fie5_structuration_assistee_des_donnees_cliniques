param(
    [string]$Reponse = (Join-Path $env:USERPROFILE 'Downloads/prescriptions-relues.json'),
    [string]$Document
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

if (-not $Document) { return }
# Ce cas de demonstration couvre uniquement la section Prescriptions.
$brouillon = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot '../populate/brouillon.json') | ConvertFrom-Json
$composition = $brouillon.entry[0].resource
$section = $composition.section[0]
$patient = @($brouillon.entry | Where-Object { $_.resource.resourceType -eq 'Patient' })
$auteur = @($brouillon.entry | Where-Object { $_.resource.resourceType -eq 'Practitioner' })
if ($brouillon.type -ne 'document' -or $composition.resourceType -ne 'Composition' -or
    $composition.section.Count -ne 1 -or $section.title -ne 'Prescriptions' -or
    $patient.Count -ne 1 -or $patient[0].fullUrl -cne $composition.subject.reference -or
    $sujetRelu -cne ('Patient/' + $patient[0].resource.id) -or
    $auteur.Count -ne 1 -or $auteur[0].fullUrl -cne $composition.author[0].reference) {
    throw 'Le brouillon ne correspond pas au cas de senologie teste.'
}
$horodatage = [DateTimeOffset]::UtcNow.ToString('o')
$id = [guid]::NewGuid().ToString()
$composition.id = $id
$composition.status = 'final'
$composition.date = $horodatage
$composition.title = 'Lettre de sortie fictive - section prescriptions'
$brouillon.entry[0].fullUrl = 'urn:uuid:' + $id
$brouillon.identifier.value = 'sortie-' + $id
$brouillon.timestamp = $horodatage
$itemsTexte = foreach ($ligne in $lignes) {
    '<li>' + [Security.SecurityElement]::Escape([string]$ligne.Produit) + ' : ' + $ligne.Jours + ' jour(s)</li>'
}
$section | Add-Member -Force NoteProperty text @{
    status = 'generated'
    div = '<div xmlns="http://www.w3.org/1999/xhtml"><ul>' + ($itemsTexte -join '') + '</ul></div>'
}
$entrees = foreach ($reference in $section.entry) {
    $source = @($brouillon.entry | Where-Object { $_.fullUrl -ceq $reference.reference })
    if ($source.Count -ne 1) { throw 'Prescription du brouillon introuvable.' }
    $extrait = @($prescriptions | Where-Object { $_.resource.id -ceq $source[0].resource.id })
    if ($extrait.Count -ne 1) { throw 'Prescription relue introuvable.' }
    $extrait[0].resource.subject.reference = $patient[0].fullUrl
    @{ fullUrl = $reference.reference; resource = $extrait[0].resource }
}
if ($entrees.Count -ne $prescriptions.Count -or @($entrees.fullUrl | Sort-Object -Unique).Count -ne $prescriptions.Count) {
    throw 'La section doit referencer chaque prescription relue une seule fois.'
}
$brouillon.entry = @($brouillon.entry[0], $patient[0], $auteur[0]) + @($entrees)
$destination = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Document)
[IO.File]::WriteAllText($destination, ($brouillon | ConvertTo-Json -Depth 60), [Text.UTF8Encoding]::new($false))
Write-Output ("Document FHIR genere : " + $destination)
