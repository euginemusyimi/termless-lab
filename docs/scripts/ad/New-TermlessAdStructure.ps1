<#
.SYNOPSIS
    Builds a small-business structure in Active Directory: OUs, groups, users, delegation.

.DESCRIPTION
    Idempotent: anything that already exists is skipped, so it is safe to re-run.
    Run it first with -WhatIf and read the output, then run it for real.
    Take a Proxmox snapshot of the domain controller before the first real run.

    Creates, under the existing HQ OU:
      Users\<Department>, Computers\Workstations, Computers\Laptops, Servers,
      Groups\Security, Groups\Distribution, Admins, ServiceAccounts, Disabled
    Creates groups (AGDLP pattern):
      GG-<Dept>              global group holding the people
      DL-FS-<Dept>-RW / -RO  domain-local groups used on file-share permissions
      GG-Helpdesk            may reset passwords and unlock accounts in the Users OUs only
      GG-IT-Admins           target of the stricter admin password policy
    Creates users from a CSV (fictional sample provided) and sets managers.

.PARAMETER CsvPath
    CSV with: SamAccountName,GivenName,Surname,Department,Title,Manager,Office,Phone

.PARAMETER InitialPassword
    SecureString. If omitted the script prompts. Never put a password in this file.
    Users must change it at first logon.

.PARAMETER UpnSuffix
    Optional extra UPN suffix (for later Entra sync, because .local cannot be verified in Entra).
    Users get this suffix when supplied.

.PARAMETER EnableRecycleBin
    Switch. Enables the AD Recycle Bin. This cannot be undone, so it is opt-in.

.EXAMPLE
    .\New-TermlessAdStructure.ps1 -CsvPath .\users.sample.csv -WhatIf

.EXAMPLE
    .\New-TermlessAdStructure.ps1 -CsvPath .\users.sample.csv -UpnSuffix example.test -EnableRecycleBin

.NOTES
    Run on the domain controller, elevated, as a domain admin.
    Requires the ActiveDirectory module (installed with the AD DS role / RSAT).
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [Parameter(Mandatory = $true)]
    [ValidateScript({ Test-Path $_ -PathType Leaf })]
    [string]$CsvPath,

    [System.Security.SecureString]$InitialPassword,

    [string]$UpnSuffix,

    [string]$RootOuName = 'HQ',

    [switch]$EnableRecycleBin
)

$ErrorActionPreference = 'Stop'
Import-Module ActiveDirectory

if (-not $InitialPassword) {
    $InitialPassword = Read-Host -Prompt 'Initial password for new users' -AsSecureString
}

$domain   = Get-ADDomain
$domainDN = $domain.DistinguishedName
$netbios  = $domain.NetBIOSName
$rootDN   = "OU=$RootOuName,$domainDN"

if (-not (Get-ADOrganizationalUnit -Filter "DistinguishedName -eq '$rootDN'")) {
    throw "Root OU $rootDN not found. Create it first or pass -RootOuName."
}

function Ensure-Ou {
    param([string]$Name, [string]$ParentDN)
    $dn = "OU=$Name,$ParentDN"
    if (Get-ADOrganizationalUnit -Filter "DistinguishedName -eq '$dn'") {
        Write-Verbose "OU exists: $dn"
    }
    elseif ($PSCmdlet.ShouldProcess($dn, 'Create OU')) {
        New-ADOrganizationalUnit -Name $Name -Path $ParentDN -ProtectedFromAccidentalDeletion $true
        Write-Host "Created OU $dn"
    }
    return $dn
}

function Ensure-Group {
    param([string]$Name, [string]$PathDN, [ValidateSet('Global', 'DomainLocal')] [string]$Scope, [string]$Description)
    if (Get-ADGroup -Filter "SamAccountName -eq '$Name'") {
        Write-Verbose "Group exists: $Name"
    }
    elseif ($PSCmdlet.ShouldProcess($Name, "Create $Scope security group")) {
        New-ADGroup -Name $Name -SamAccountName $Name -GroupScope $Scope -GroupCategory Security `
            -Path $PathDN -Description $Description
        Write-Host "Created group $Name"
    }
}

function Ensure-Member {
    param([string]$Group, [string]$Member)
    if (-not (Get-ADGroup -Filter "SamAccountName -eq '$Group'")) { return }
    if (-not (Get-ADObject -Filter "SamAccountName -eq '$Member'")) { return }
    $already = Get-ADGroupMember -Identity $Group | Where-Object { $_.SamAccountName -eq $Member }
    if (-not $already -and $PSCmdlet.ShouldProcess("$Group", "Add member $Member")) {
        Add-ADGroupMember -Identity $Group -Members $Member
    }
}

# ---------- 1. OU structure ----------
$users    = Ensure-Ou 'Users' $rootDN
$comps    = Ensure-Ou 'Computers' $rootDN
$null     = Ensure-Ou 'Workstations' $comps
$null     = Ensure-Ou 'Laptops' $comps
$null     = Ensure-Ou 'Servers' $rootDN
$groups   = Ensure-Ou 'Groups' $rootDN
$secOu    = Ensure-Ou 'Security' $groups
$null     = Ensure-Ou 'Distribution' $groups
$null     = Ensure-Ou 'Admins' $rootDN
$null     = Ensure-Ou 'ServiceAccounts' $rootDN
$null     = Ensure-Ou 'Disabled' $rootDN

# ---------- 2. Read the CSV ----------
$rows = Import-Csv -Path $CsvPath
$departments = $rows.Department | Sort-Object -Unique

foreach ($d in $departments) {
    $null = Ensure-Ou $d $users
}

# ---------- 3. Groups (AGDLP) ----------
foreach ($d in $departments) {
    Ensure-Group "GG-$d"        $secOu 'Global'      "People in $d"
    Ensure-Group "DL-FS-$d-RW"  $secOu 'DomainLocal' "Read/write on the $d file share"
    Ensure-Group "DL-FS-$d-RO"  $secOu 'DomainLocal' "Read-only on the $d file share"
    Ensure-Member "DL-FS-$d-RW" "GG-$d"
}
Ensure-Group 'GG-Helpdesk'  $secOu 'Global' 'Reset passwords and unlock accounts in the Users OUs'
Ensure-Group 'GG-IT-Admins' $secOu 'Global' 'Administrators; subject to the stricter password policy'

# ---------- 4. Optional UPN suffix ----------
if ($UpnSuffix) {
    if ((Get-ADForest).UPNSuffixes -notcontains $UpnSuffix -and
        $PSCmdlet.ShouldProcess($UpnSuffix, 'Add UPN suffix to forest')) {
        Set-ADForest -Identity (Get-ADForest) -UPNSuffixes @{ Add = $UpnSuffix }
        Write-Host "Added UPN suffix $UpnSuffix"
    }
}
$suffix = if ($UpnSuffix) { $UpnSuffix } else { $domain.DNSRoot }

# ---------- 5. Users ----------
foreach ($r in $rows) {
    $sam = $r.SamAccountName
    if (Get-ADUser -Filter "SamAccountName -eq '$sam'") {
        Write-Verbose "User exists: $sam"
        continue
    }
    $path = "OU=$($r.Department),$users"
    if ($PSCmdlet.ShouldProcess($sam, "Create user in $path")) {
        New-ADUser -SamAccountName $sam `
            -UserPrincipalName "$sam@$suffix" `
            -Name "$($r.GivenName) $($r.Surname)" `
            -GivenName $r.GivenName -Surname $r.Surname `
            -DisplayName "$($r.GivenName) $($r.Surname)" `
            -Department $r.Department -Title $r.Title `
            -Office $r.Office -OfficePhone $r.Phone `
            -Company 'Termless Solution (lab)' `
            -Path $path `
            -AccountPassword $InitialPassword `
            -ChangePasswordAtLogon $true `
            -Enabled $true
        Write-Host "Created user $sam"
    }
    Ensure-Member "GG-$($r.Department)" $sam
}

# Managers second, so every user exists first
foreach ($r in $rows) {
    if ([string]::IsNullOrWhiteSpace($r.Manager)) { continue }
    $u = Get-ADUser -Filter "SamAccountName -eq '$($r.SamAccountName)'" -Properties Manager
    $m = Get-ADUser -Filter "SamAccountName -eq '$($r.Manager)'"
    if ($u -and $m -and $u.Manager -ne $m.DistinguishedName -and
        $PSCmdlet.ShouldProcess($r.SamAccountName, "Set manager to $($r.Manager)")) {
        Set-ADUser -Identity $u -Manager $m
    }
}

# ---------- 6. Delegation: Helpdesk on the Users OU only ----------
# Reset Password, plus write lockoutTime (unlock) and pwdLastSet (force change at next logon)
if ((Get-ADGroup -Filter "SamAccountName -eq 'GG-Helpdesk'") -and
    $PSCmdlet.ShouldProcess($users, 'Delegate password reset and unlock to GG-Helpdesk')) {
    $principal = "$netbios\GG-Helpdesk"
    dsacls $users /I:S /G "${principal}:CA;Reset Password;user" | Out-Null
    dsacls $users /I:S /G "${principal}:RPWP;lockoutTime;user"  | Out-Null
    dsacls $users /I:S /G "${principal}:RPWP;pwdLastSet;user"   | Out-Null
    Write-Host 'Delegated password reset and unlock to GG-Helpdesk on the Users OU'
}

# ---------- 7. Fine-grained password policy for admins ----------
$psoName = 'PSO-Admins'
if (-not (Get-ADFineGrainedPasswordPolicy -Filter "Name -eq '$psoName'") -and
    $PSCmdlet.ShouldProcess($psoName, 'Create fine-grained password policy')) {
    New-ADFineGrainedPasswordPolicy -Name $psoName -Precedence 10 `
        -MinPasswordLength 14 -ComplexityEnabled $true `
        -LockoutThreshold 5 -LockoutDuration '00:30:00' -LockoutObservationWindow '00:30:00' `
        -MinPasswordAge '1.00:00:00' -MaxPasswordAge '90.00:00:00' -PasswordHistoryCount 24 `
        -ReversibleEncryptionEnabled $false
    if (Get-ADGroup -Filter "SamAccountName -eq 'GG-IT-Admins'") {
        Add-ADFineGrainedPasswordPolicySubject -Identity $psoName -Subjects 'GG-IT-Admins'
    }
    Write-Host "Created $psoName and applied it to GG-IT-Admins"
}

# ---------- 8. Recycle Bin (opt-in, irreversible) ----------
if ($EnableRecycleBin) {
    $feature = Get-ADOptionalFeature -Filter "Name -eq 'Recycle Bin Feature'"
    if (-not $feature.EnabledScopes -and
        $PSCmdlet.ShouldProcess($domain.Forest, 'Enable AD Recycle Bin (cannot be undone)')) {
        Enable-ADOptionalFeature -Identity 'Recycle Bin Feature' `
            -Scope ForestOrConfigurationSet -Target $domain.Forest -Confirm:$false
        Write-Host 'AD Recycle Bin enabled'
    }
}

Write-Host "Done. Verify with: Get-ADOrganizationalUnit -Filter * -SearchBase '$rootDN' | Select-Object Name,DistinguishedName"
