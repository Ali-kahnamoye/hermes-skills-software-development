---
name: windows-process-forensics
description: "Use when a process, port or file lock must be identified."
version: 1.0.0
author: Hermes
license: MIT
platforms: [windows]
metadata:
  hermes:
    tags: [windows, processes, task-manager, file-locks, ports, troubleshooting]
---

# Windows process forensics (who is chewing the CPU, who holds the file)

## When to Use

The user asks "what was using my PC last night", "this folder won't delete — which app has it open",
"what is on port 5432", or Task Manager itself hangs while the machine is busy.

## Fast path: Argus (open-source task manager, Rust)

Argus (github `Ray-lea/Argus`, AGPL-3.0, `argustask.com`, installer ~10 MiB, Windows 10 22H2+/11,
x64 + ARM64) replaces Task Manager + Resource Monitor + Process Explorer for this job and is worth
installing when this kind of question repeats:

- **30 days of history** (5-second samples): click a past spike and it lists the processes that were
  busy at that moment — this is the only way to answer "what was slow at 2 a.m.?".
- **File locks**: drag a file or folder onto the window, it lists the processes holding it (Restart
  Manager + handle enumeration), and lets you end them.
- **Ports**: search TCP/UDP endpoints by port and jump to the owning process.
- **Leak markers**: processes that quietly leak handles/threads are flagged.
- **MCP interface, off by default** — leave it off unless the user wants an agent to query it.

Prefer Argus for interactive diagnosis; the CLI recipes below are for scripts and headless turns.

## CLI equivalents (no install, answer in one call)

```powershell
# who is on a port (works without admin for own-user listeners)
Get-NetTCPConnection -LocalPort 5432 | Select-Object OwningProcess,State,RemoteAddress |
  ForEach-Object { $_ | Add-Member -PassThru NoteProperty Name (Get-Process -Id $_.OwningProcess).ProcessName }

# what is eating CPU / memory right now
Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Name,Id,CPU,WS

# who holds a file open (Restart Manager API — no Sysinternals needed)
powershell -c "& { $f='C:\path\file.ext'; Add-Type -TypeDefinition @'
using System;using System.Runtime.InteropServices;
public class RM{[DllImport(\"rstrtmgr.dll\",CharSet=CharSet.Unicode)]public static extern int RmStartSession(out uint p,uint f,string k);
[DllImport(\"rstrtmgr.dll\")]public static extern int RmRegisterResources(uint p,uint n,string[] f,uint na,IntPtr a,uint ns,string[] s);
[DllImport(\"rstrtmgr.dll\")]public static extern int RmGetList(uint p,out uint n,ref uint na,IntPtr info,ref uint r);}
'@; $s=0; [RM]::RmStartSession([ref]$s,0,[guid]::NewGuid().ToString()) | Out-Null;
[RM]::RmRegisterResources($s,1,@($f),0,$null,0,$null) | Out-Null;
$n=0;$a=0;[RM]::RmGetList($s,[ref]$n,[ref]$a,[IntPtr]::Zero,[ref]$n) | Out-Null; \"holders: $n\" }"
```

Sysinternals fallbacks when available: `handle.exe -a <file>`, `openfiles /query`, `handle64.exe`.
`Get-Process -Id <pid> | Select-Object Path,StartTime,CPU` to decide whether ending it is safe.

## Rules

- **Never `taskkill /F` a system process** (svchost, lsass, wininit, csrss, System, Registry,
  MsMpEng) — ask the user, and prefer the owning application's own quit path.
- Ending a process that holds a file loses unsaved work: name the process and what it is before
  offering to end it.
- When the machine is too slow to launch Task Manager, Argus or `Get-Process` from an already-open
  shell is the difference between diagnosable and not — reach for the CLI first in that state.
- Report numbers the user can act on ("System, pid 4, 2.1 GB, growing 40 MB/min since 03:10"), not
  just a process name.
