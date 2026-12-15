# Mercan: git deposunu mercan\ alt klasorunden proje kokune tasir.
# Calistir: powershell -ExecutionPolicy Bypass -File depoyu_tasi.ps1
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$sub  = Join-Path $root 'mercan'
$log  = Join-Path $root 'depo_tasima.log'
Start-Transcript -Path $log -Force | Out-Null

function Same($a, $b) {
    if (-not (Test-Path -LiteralPath $a) -or -not (Test-Path -LiteralPath $b)) { return $false }
    return (Get-FileHash -LiteralPath $a).Hash -eq (Get-FileHash -LiteralPath $b).Hash
}

function Find-Git {
    $c = Get-Command git -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    $cands = @()
    $cands += Get-ChildItem -Path "$env:LOCALAPPDATA\GitHubDesktop\app-*\resources\app\git\cmd\git.exe" -ErrorAction SilentlyContinue |
              Sort-Object FullName -Descending | ForEach-Object { $_.FullName }
    $cands += "$env:ProgramFiles\Git\cmd\git.exe", "${env:ProgramFiles(x86)}\Git\cmd\git.exe",
              "$env:LOCALAPPDATA\Programs\Git\cmd\git.exe"
    foreach ($x in $cands) { if ($x -and (Test-Path -LiteralPath $x)) { return $x } }
    return $null
}

try {
    Set-Location -LiteralPath $root
    Write-Host "== Kontroller =="
    $git = Find-Git
    if ($git) { Write-Host "Git bulundu: $git"; & $git --version }
    else { Write-Host "Git komut satirinda yok. Tasima yapilacak, commit'i GitHub Desktop'tan yaparsin." }
    if (Test-Path -LiteralPath (Join-Path $root '.git')) { throw "Ana klasorde zaten .git var, hicbir sey yapilmadi." }
    if (-not (Test-Path -LiteralPath (Join-Path $sub '.git'))) { throw "mercan\.git bulunamadi, hicbir sey yapilmadi." }

    if ($git) {
        Push-Location -LiteralPath $sub
        Write-Host "Dal:" (& $git rev-parse --abbrev-ref HEAD)
        Write-Host "Uzak depo:"; & $git remote -v
        Write-Host "Kaydedilmemis degisiklikler (varsa):"; & $git status --short
        Pop-Location
    }

    Write-Host "== Tasiniyor =="
    Move-Item -LiteralPath (Join-Path $sub '.git') -Destination (Join-Path $root '.git')
    Write-Host ".git -> kok"

    foreach ($f in '.gitattributes', '.gitignore', 'README.tr.md') {
        $s = Join-Path $sub $f; $d = Join-Path $root $f
        if (Test-Path -LiteralPath $s) {
            if (-not (Test-Path -LiteralPath $d)) { Move-Item -LiteralPath $s -Destination $d; Write-Host "$f -> kok" }
            elseif (Same $s $d) { Remove-Item -LiteralPath $s; Write-Host "$f zaten kokte (ayni), alt kopya silindi" }
            else { Write-Host "UYARI: $f kokte farkli, alt kopya birakildi" }
        }
    }

    # README.md: kokteki ile ayniysa alt kopyayi kaldir
    $s = Join-Path $sub 'README.md'; $d = Join-Path $root 'README.md'
    if (Test-Path -LiteralPath $s) {
        if (Same $s $d) { Remove-Item -LiteralPath $s; Write-Host "README.md alt kopya silindi (ayni)" }
        else { Write-Host "UYARI: README.md farkli, alt kopya birakildi" }
    }

    # docs: kokte yoksa tasi
    $s = Join-Path $sub 'docs'; $d = Join-Path $root 'docs'
    if (Test-Path -LiteralPath $s) {
        if (-not (Test-Path -LiteralPath $d)) { Move-Item -LiteralPath $s -Destination $d; Write-Host "docs -> kok" }
        else { Write-Host "UYARI: kokte docs zaten var, alt docs birakildi" }
    }

    # assets: kokte ayni dosyalar varsa alt kopyayi kaldir
    $s = Join-Path $sub 'assets'
    if (Test-Path -LiteralPath $s) {
        $allSame = $true
        foreach ($f in Get-ChildItem -LiteralPath $s -File) {
            if (-not (Same $f.FullName (Join-Path (Join-Path $root 'assets') $f.Name))) { $allSame = $false }
        }
        if ($allSame) { Remove-Item -LiteralPath $s -Recurse; Write-Host "mercan\assets silindi (kokteki ile ayni)" }
        else { Write-Host "UYARI: mercan\assets kokten farkli, birakildi" }
    }

    # .gitignore'a proje kokune ozel satirlar
    $gi = Join-Path $root '.gitignore'
    $need = @('.venv/', 'build/', 'dist/', '*.spec', '__pycache__/', 'depo_tasima.log')
    $have = if (Test-Path -LiteralPath $gi) { Get-Content -LiteralPath $gi } else { @() }
    $add = $need | Where-Object { $have -notcontains $_ }
    if ($add) { Add-Content -LiteralPath $gi -Value ("`n# Mercan`n" + ($add -join "`n")); Write-Host ".gitignore eklendi: $($add -join ', ')" }

    if ($git) {
        Write-Host "== Git =="
        & $git add -A
        & $git status --short | Select-Object -First 60
        & $git commit -m "Depoyu proje kokune tasi: main.py, kurulum betikleri ve GitHub Actions artik depoda"
        & $git log --oneline -3
    }
    Write-Host "== TAMAM: depo artik $root =="
} catch {
    Write-Host "HATA: $($_.Exception.Message)"
} finally {
    Stop-Transcript | Out-Null
}
