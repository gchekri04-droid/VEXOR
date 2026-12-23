# Installs the Store package on this (throwaway) build machine and checks that VEXOR runs from it.
# It signs a temporary copy with a temporary certificate. The real package is left unsigned: the Store signs it.
# Run it in Windows PowerShell 5.1, where the certificate and Appx commands are built in.
# This does not test Smart App Control, which only accepts the Store's own signature.
param([Parameter(Mandatory)][string]$Package, [Parameter(Mandatory)][string]$SdkBin)
$ErrorActionPreference = 'Stop'

[xml]$m = Get-Content dist\msix\AppxManifest.xml
$cert = New-SelfSignedCertificate -Type Custom -Subject $m.Package.Identity.Publisher -KeyUsage DigitalSignature `
  -CertStoreLocation Cert:\CurrentUser\My -TextExtension '2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}'
Export-Certificate -Cert $cert -FilePath "$env:TEMP\vexor-test.cer" | Out-Null
Import-Certificate "$env:TEMP\vexor-test.cer" -CertStoreLocation Cert:\LocalMachine\TrustedPeople | Out-Null
$copy = "$env:TEMP\vexor-test.msix"
Copy-Item $Package $copy -Force
& "$SdkBin\signtool.exe" sign /fd SHA256 /sha1 $cert.Thumbprint $copy
if ($LASTEXITCODE -ne 0) { throw 'test signing failed' }

Add-AppxPackage $copy
$pkg = Get-AppxPackage $m.Package.Identity.Name
if (-not $pkg) { throw 'the package did not install' }
"Installed $($pkg.PackageFullName)"

# 1. The self-test, run inside the package.
$report = "$PWD\selftest-store.txt"
Invoke-CommandInDesktopPackage -PackageFamilyName $pkg.PackageFamilyName -AppId VEXOR `
  -Command "$($pkg.InstallLocation)\VEXOR.exe" -Args "--selftest `"$report`""
for ($i = 0; $i -lt 60 -and -not (Test-Path $report); $i++) { Start-Sleep 1 }
Start-Sleep 1
$text = Get-Content $report -Raw
$text
if ($text -match 'FAIL') { throw 'self-test failed inside the package' }
if ($text -notmatch [regex]::Escape("store package $($pkg.PackageFullName)")) { throw 'VEXOR did not see that it is the Store version' }

# 2. A normal start, the way the Start menu does it. It must still be running after 10 seconds.
Start-Process explorer.exe "shell:AppsFolder\$($pkg.PackageFamilyName)!VEXOR"
Start-Sleep 10
$p = Get-Process VEXOR -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$($pkg.InstallLocation)*" }
if (-not $p) { throw 'VEXOR did not stay open' }
'VEXOR started from the package and stayed open'
$p | Stop-Process -Force
Start-Sleep 2
Remove-AppxPackage $pkg.PackageFullName
'Uninstalled'
