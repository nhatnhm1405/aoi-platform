# Stores the AOI environment variables in SSM Parameter Store. Prints names only, never values.
# Generates the passwords, asks for the HR admin email and the Gemini key, skips existing names.
param([ValidateSet('staging','production')][string]$Environment = 'staging', [switch]$DryRun)
$ErrorActionPreference = 'Stop'
$region = 'ap-southeast-1'
$aws = @('--region', $region)

$account = aws sts get-caller-identity --query Account --output text @aws
if ($LASTEXITCODE -ne 0) { throw 'Not signed in. Run: aws login' }
if (-not $env:AOI_AWS_ACCOUNT -or $account -ne $env:AOI_AWS_ACCOUNT) { throw 'Set AOI_AWS_ACCOUNT to the 12-digit ID of the AOI account and sign in to that account.' }

function New-Secret([int]$Length) {
    $chars = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz23456789'.ToCharArray()
    -join (1..$Length | ForEach-Object { $chars[[Security.Cryptography.RandomNumberGenerator]::GetInt32($chars.Length)] })
}

$path = "/aoi/$Environment"
$existing = @((aws ssm get-parameters-by-path --path "$path/" --query 'Parameters[].Name' --output text @aws) -split '\s+' | Where-Object { $_ })
if ($LASTEXITCODE -ne 0) { throw 'Cannot read Parameter Store.' }

if ($DryRun) { $email = 'dry-run@example.com'; $gemini = 'dry-run' }
else {
    $email = (Read-Host 'HR admin email (used to sign in to AOI)').Trim()
    if ($email -notmatch '^[^@\s]+@[^@\s]+\.[^@\s]+$') { throw 'Invalid email.' }
    $gemini = ([Net.NetworkCredential]::new('', (Read-Host 'Gemini API key (hidden)' -AsSecureString))).Password.Trim()
    if (-not $gemini) { throw 'The Gemini key is empty.' }
}

$domain = if ($Environment -eq 'production') { 'aoiplatform.io.vn' } else { 'staging.aoiplatform.io.vn' }
$items = [ordered]@{
    DOMAIN = @('String', $domain); PROJECT_NAME = @('String', 'AOI')
    AI_PROVIDER = @('String', 'gemini'); AI_TTS_PROVIDER = @('String', 'gemini')
    AWS_REGION = @('String', $region); AWS_LOG_GROUP = @('String', $path)
    FIRST_SUPERUSER = @('String', $email)
    FIRST_SUPERUSER_PASSWORD = @('SecureString', (New-Secret 20))
    SECRET_KEY = @('SecureString', (New-Secret 64))
    POSTGRES_PASSWORD = @('SecureString', (New-Secret 32))
    GEMINI_API_KEY = @('SecureString', $gemini)
}
foreach ($k in $items.Keys) {
    $name = "$path/$k"
    if ($existing -contains $name) { Write-Host "skip   $name (already exists)"; continue }
    if ($DryRun) { Write-Host "would create $name ($($items[$k][0]), $($items[$k][1].Length) characters)"; continue }
    aws ssm put-parameter --name $name --type $items[$k][0] --value $items[$k][1] --tags "Key=project,Value=aoi" "Key=aoi:env,Value=$Environment" @aws --output text | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Failed to create $name" }
    Write-Host "created $name"
}
Write-Host 'Done.'
