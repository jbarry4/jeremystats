param([string]$Deck, [string]$Png, [int]$Width = 4800, [string]$Pdf = "")
# Opens a deck read-only and without a window, exports slide 1 to PNG (and the deck to PDF if asked), and closes only that
# deck. PowerPoint is quit only if it was not already running, so the user's open decks are never touched.
# (code/export.ps1, from draft1, quits PowerPoint outright: do not use it while the user has decks open.)
$wasRunning = $null -ne (Get-Process POWERPNT -ErrorAction SilentlyContinue)
$app = New-Object -ComObject PowerPoint.Application
$pres = $null
try {
    $pres = $app.Presentations.Open($Deck, $true, $true, $false)
    $w = $pres.PageSetup.SlideWidth; $h = $pres.PageSetup.SlideHeight
    $pres.Slides.Item(1).Export($Png, "PNG", $Width, [int]($Width * $h / $w))
    if ($Pdf) { $pres.SaveAs($Pdf, 32) }
    "exported $Png" + $(if ($Pdf) { " and $Pdf" } else { "" })
} finally {
    if ($pres) { $pres.Close() }
    if (-not $wasRunning -and $app.Presentations.Count -eq 0) { $app.Quit() }
}
