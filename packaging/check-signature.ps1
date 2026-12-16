param([Parameter(Mandatory)][string]$Path)
$ErrorActionPreference = 'Stop'
$file = Get-Item -LiteralPath $Path
$signature = Get-AuthenticodeSignature -LiteralPath $file.FullName
if ($signature.Status -ne 'Valid' -or !$signature.TimeStamperCertificate) {
    throw 'Expected a valid, timestamped Authenticode signature'
}
$publisher = $signature.SignerCertificate.GetNameInfo(
    [System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
if ($publisher -ne 'SignPath Foundation') { throw 'Unexpected signing certificate' }
$version = (Get-Content sona/runtime.py | Select-String '^VERSION = "([0-9.]+)"$').Matches.Groups[1].Value
if (!$version -or $file.VersionInfo.ProductName -ne 'Sonaform' -or $file.VersionInfo.ProductVersion -ne $version) {
    throw 'Unexpected signed product or version'
}
