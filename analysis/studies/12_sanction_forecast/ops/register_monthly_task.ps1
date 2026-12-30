# Registers \Integrity\Sanction forecast monthly (run as Mark, no administrator rights needed).
#   powershell -NoProfile -ExecutionPolicy Bypass -File analysis\studies\12_sanction_forecast\ops\register_monthly_task.ps1
# Days 5-12 of every month, hourly from 07:00 to 19:00 (Repetition PT1H for PT12H). Task Scheduler does NOT treat a
# non-zero exit code as a failure, so RestartOnFailure never retries a deferral (tested 24 Nov 2026, F9 section 1);
# the hourly repetition is the retry. Every start after the month's snapshot is done exits at once (monthly marker in
# data\state). A missed start runs when the computer is next on (StartWhenAvailable); a start while one runs is
# ignored (IgnoreNew); a run is stopped after 3 hours; RestartOnFailure covers launch failures only. The job runs on
# battery power. No manual override flags here, and no credentials: the job reads Snowflake credentials from
# %USERPROFILE%\.snowflake\connections.toml through the connector.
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
      <Repetition><Interval>PT1H</Interval><Duration>PT12H</Duration><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
      <StartBoundary>2026-12-05T07:00:00</StartBoundary>
      <Enabled>true</Enabled>
      <ScheduleByMonth>
        <DaysOfMonth><Day>5</Day><Day>6</Day><Day>7</Day><Day>8</Day><Day>9</Day><Day>10</Day><Day>11</Day><Day>12</Day></DaysOfMonth>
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
    <RestartOnFailure><Interval>PT15M</Interval><Count>3</Count></RestartOnFailure>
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
