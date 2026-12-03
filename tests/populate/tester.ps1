param([string]$Base = 'http://localhost:8090/fhir')
$ErrorActionPreference = 'Stop'
$q = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'questionnaire.json') | ConvertFrom-Json
$b = Get-Content -Raw -Encoding UTF8 (Join-Path $PSScriptRoot 'brouillon.json') | ConvertFrom-Json
$body = @{
    resourceType = 'Parameters'
    parameter = @(
        @{name='questionnaire'; resource=$q}
        @{name='subject'; valueReference=@{reference='Patient/patiente-demo'}}
        @{name='local'; valueBoolean=$false}
        @{name='context'; part=@(
            @{name='name'; valueString='patient'}
            @{name='content'; resource=($b.entry.resource | Where-Object { $_.resourceType -eq 'Patient' })}
        )}
        @{name='context'; part=@(
            @{name='name'; valueString='brouillon'}
            @{name='content'; resource=$b}
        )}
    )
} | ConvertTo-Json -Depth 50
$endpoint = $Base.TrimEnd('/') + '/Questionnaire/$populate'
try {
    $result = Invoke-RestMethod -Method Post -Uri $endpoint -Headers @{Accept='application/fhir+json'} -ContentType 'application/fhir+json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
} catch {
    if ($_.ErrorDetails.Message) { Write-Output $_.ErrorDetails.Message }
    throw
}
$qr = $result
if ($result.resourceType -eq 'Parameters') {
    $qr = @($result.parameter | ForEach-Object { $_.resource } | Where-Object { $_.resourceType -eq 'QuestionnaireResponse' })[0]
}
$groups = @($qr.item | Where-Object { $_.linkId -eq 'prescription' })
$rows = @(foreach ($group in $groups) {
    $name = @($group.item | Where-Object { $_.linkId -eq 'produit' } | ForEach-Object { $_.answer } | Where-Object { $null -ne $_ })
    $days = @($group.item | Where-Object { $_.linkId -eq 'duree-jours' } | ForEach-Object { $_.answer } | Where-Object { $null -ne $_ })
    [pscustomobject]@{Produit=$name.valueString; Jours=$days.valueQuantity.value; NbProduits=$name.Count; NbDurees=$days.Count}
})
$rows | Format-Table Produit,Jours | Out-Host
$a = @($rows | Where-Object { $_.Produit -ceq 'Produit A' -and $_.NbProduits -eq 1 -and $_.NbDurees -eq 1 -and $_.Jours -eq 2 })
$bRows = @($rows | Where-Object { $_.Produit -ceq 'Produit B' -and $_.NbProduits -eq 1 -and $_.NbDurees -eq 0 })
if ($qr.resourceType -ne 'QuestionnaireResponse' -or $qr.subject.reference -notmatch '(^|/)Patient/patiente-demo$' -or $rows.Count -ne 2 -or $a.Count -ne 1 -or $bRows.Count -ne 1) {
    $result | ConvertTo-Json -Depth 50 | Write-Output
    throw 'Resultat inattendu : voir la reponse FHIR ci-dessus.'
}
Write-Output 'OK - A = 2 jours ; B = duree non renseignee.'

