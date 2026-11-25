# Registers \Integrity\Sanction forecast monthly (run as Mark, no administrator rights needed).
#   powershell -NoProfile -ExecutionPolicy Bypass -File analysis\studies\12_sanction_forecast\ops\register_monthly_task.ps1
# Monthly on day 5 at 07:00. A missed start runs when the computer is next on (StartWhenAvailable); a second start
# while one runs is ignored (IgnoreNew); a deferral (exit 3, a Prozorro refresh still running) or a failure is retried
# hourly up to 12 times; the run is stopped after 3 hours. No credentials appear here: the job reads Snowflake
# credentials from %USERPROFILE%\.snowflake\connections.toml through the connector.
$repo   = "C:\Users\markc\Downloads\ukraine"
$python = "C:\Users\markc\AppData\Local\Programs\Python\Python312\python.exe"
$job    = "analysis\studies\12_sanction_forecast\monthly.py"
$log    = "data\logs\forecast_monthly.log"
if (-not (Test-Path $python)) { throw "Python not found at $python" }
New-Item -ItemType Directory -Force "$repo\data\logs" | Out-Null
$user = "$env:USERDOMAIN\$env:USERNAME"
$args_ = "/c set PYTHONIOENCODING=utf-8&& `"$python`" $job >> $log 2>&1"
$argsXml = [System.Security.SecurityElement]::Escape($args_)   # & and > must be escaped inside XML
$xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>Integrity Console: monthly sanction-forecast snapshot and monitoring (docs/forecast/F9).</Description></RegistrationInfo>
  <Triggers>
    <CalendarTrigger>
      <StartBoundary>2026-12-05T07:00:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByMonth>
        <DaysOfMonth><Day>5</Day></DaysOfMonth>
        <Months><January/><February/><March/><April/><May/><June/><July/><August/><September/><October/><November/><December/></Months>
      </ScheduleByMonth>
    </CalendarTrigger>
  </Triggers>
  <Principals><Principal id="Author"><UserId>$user</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <ExecutionTimeLimit>PT3H</ExecutionTimeLimit>
    <RestartOnFailure><Interval>PT1H</Interval><Count>12</Count></RestartOnFailure>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>cmd.exe</Command><Arguments>$argsXml</Arguments><WorkingDirectory>$repo</WorkingDirectory></Exec>
  </Actions>
</Task>
"@
Register-ScheduledTask -TaskPath "\Integrity\" -TaskName "Sanction forecast monthly" -Xml $xml -Force | Out-Null
Get-ScheduledTask -TaskPath "\Integrity\" -TaskName "Sanction forecast monthly" | Get-ScheduledTaskInfo |
    Format-List TaskName, NextRunTime, LastRunTime, LastTaskResult
