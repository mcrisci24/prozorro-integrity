# Registers the B1 v3 prospective-test tasks under \Integrity\ (run as Mark, no administrator rights needed).
#   powershell -NoProfile -ExecutionPolicy Bypass -File analysis\studies\14_bid_intelligence\ops\register_bid_tasks.ps1
#
# Bid prospective snapshot: daily from 04:00, hourly until 16:00. The job scores only after today's 03:00 Prozorro
#   feed refresh has finished with status ok (data\bronze\prozorro_feed\refresh_log.jsonl) and no refresh.lock is
#   present; otherwise it defers (exit 3) and the next hourly start tries again. Each refresh is consumed once, so
#   every later start that day exits at once.
# Bid prospective outcomes: Mondays from 05:00, hourly until 11:00; joins awards and cancellations, then writes the
#   monitoring report. Once per ISO week.
# Task Scheduler does not treat a non-zero exit code as a failure, so the hourly repetition is the retry;
# RestartOnFailure covers launch failures only. Missed starts run when the computer is next on (StartWhenAvailable);
# a start while one runs is ignored (IgnoreNew). No credentials here: the job reads
# %USERPROFILE%\.snowflake\connections.toml through the connector. Neither task can write current.json.
$repo   = "C:\Users\markc\Downloads\ukraine"
$python = "C:\Users\markc\AppData\Local\Programs\Python\Python312\python.exe"
$job    = "analysis\studies\14_bid_intelligence\prospective_job.py"
if (-not (Test-Path $python)) { throw "Python not found at $python" }
New-Item -ItemType Directory -Force "$repo\data\logs" | Out-Null
$user = "$env:USERDOMAIN\$env:USERNAME"

function Register-BidTask([string]$name, [string]$mode, [string]$trigger, [string]$limit, [string]$description) {
    $log = "data\logs\bid_prospective_$mode.log"     # one log per task: cmd cannot append to a file another task holds open
    $a = "/c set PYTHONIOENCODING=utf-8&& `"$python`" $job $mode >> $log 2>&1"
    $argsXml = [System.Security.SecurityElement]::Escape($a)
    $xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.4" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo><Description>$description</Description></RegistrationInfo>
  <Triggers>
$trigger
  </Triggers>
  <Principals><Principal id="Author"><UserId>$user</UserId><LogonType>InteractiveToken</LogonType><RunLevel>LeastPrivilege</RunLevel></Principal></Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable>
    <ExecutionTimeLimit>$limit</ExecutionTimeLimit>
    <RestartOnFailure><Interval>PT15M</Interval><Count>3</Count></RestartOnFailure>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec><Command>cmd.exe</Command><Arguments>$argsXml</Arguments><WorkingDirectory>$repo</WorkingDirectory></Exec>
  </Actions>
</Task>
"@
    Register-ScheduledTask -TaskPath "\Integrity\" -TaskName $name -Xml $xml -Force | Out-Null
}

$daily = @"
    <CalendarTrigger>
      <Repetition><Interval>PT1H</Interval><Duration>PT12H</Duration><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
      <StartBoundary>2026-12-02T04:00:00</StartBoundary>
      <EndBoundary>2027-02-08T00:00:00</EndBoundary>
      <Enabled>true</Enabled>
      <ScheduleByDay><DaysInterval>1</DaysInterval></ScheduleByDay>
    </CalendarTrigger>
"@
$weekly = @"
    <CalendarTrigger>
      <Repetition><Interval>PT1H</Interval><Duration>PT6H</Duration><StopAtDurationEnd>false</StopAtDurationEnd></Repetition>
      <StartBoundary>2026-12-07T05:00:00</StartBoundary>
      <EndBoundary>2027-04-06T00:00:00</EndBoundary>
      <Enabled>true</Enabled>
      <ScheduleByWeek><WeeksInterval>1</WeeksInterval><DaysOfWeek><Monday /></DaysOfWeek></ScheduleByWeek>
    </CalendarTrigger>
"@
Register-BidTask "Bid prospective snapshot" "daily" $daily "PT2H" "Integrity Console: B1 v3 prospective bid snapshot after the nightly feed refresh (docs/bid/B1_validation_protocol_v3.md)."
Register-BidTask "Bid prospective outcomes" "weekly" $weekly "PT2H" "Integrity Console: B1 v3 weekly outcome join and monitoring report (docs/bid/B1_validation_protocol_v3.md)."
foreach ($n in "Bid prospective snapshot", "Bid prospective outcomes") {
    Get-ScheduledTask -TaskPath "\Integrity\" -TaskName $n | Get-ScheduledTaskInfo | Format-List TaskName, NextRunTime, LastRunTime, LastTaskResult
}
