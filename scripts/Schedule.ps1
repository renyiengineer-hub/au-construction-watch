param([switch]$Remove,[switch]$Download,[switch]$ArchivePages)
$ErrorActionPreference = 'Stop'
$name = 'AU Construction Watch - weekly'
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm
    return
}
$python = (& py -3 -c "import sys;assert sys.version_info >= (3,11);print(sys.executable)")
if ($LASTEXITCODE -ne 0) { throw 'Python 3.11 or newer required' }
$file = Join-Path $PSScriptRoot 'watch.py'
$options = '"' + $file + '"'
if ($Download) { $options += " --download" }
if ($ArchivePages) { $options += " --archive-pages" }
$action = New-ScheduledTaskAction -Execute $python -Argument $options
$trigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Sunday -At '22:00'
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Description 'Checks public Australian construction sources. Local reports only.'
