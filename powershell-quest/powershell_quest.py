#!/usr/bin/env python3
# --------------------------------------------------------------------------- #
#  PowerShell Quest — a Windows PowerShell command-line practice game.         #
#  Companion to Command Quest (Linux). Built from the Windows PowerShell Lab.  #
#                                                                             #
#  Pure Python 3, standard library only. Nothing you type is ever executed —   #
#  it is a recall game, so `Remove-Item -Recurse -Force` here deletes nothing. #
#  Runs anywhere Python does, including Linux — you do not need Windows.       #
# --------------------------------------------------------------------------- #
"""PowerShell Quest — practise PowerShell cmdlets as an adventure game."""

from __future__ import annotations

import getpass
import json
import os
import random
import re
import sys
import textwrap
from pathlib import Path

# --------------------------------------------------------------------------- #
#  Colour                                                                      #
# --------------------------------------------------------------------------- #
_USE_COLOR = (os.environ.get("FORCE_COLOR") is not None) or (
    sys.stdout.isatty() and os.environ.get("TERM") not in (None, "dumb")
)
if "--no-color" in sys.argv:
    _USE_COLOR = False


class C:
    def _c(code):
        return code if _USE_COLOR else ""

    RESET = _c("\033[0m")
    BOLD = _c("\033[1m")
    DIM = _c("\033[2m")
    RED = _c("\033[31m")
    GREEN = _c("\033[32m")
    YELLOW = _c("\033[33m")
    BLUE = _c("\033[34m")
    MAGENTA = _c("\033[35m")
    CYAN = _c("\033[36m")
    WHITE = _c("\033[97m")
    GREY = _c("\033[90m")


USER = getpass.getuser()
PSUSER = USER.capitalize()
SAVE = Path.home() / ".local" / "share" / "powershell-quest" / "progress.json"

# --------------------------------------------------------------------------- #
#  Answer checking                                                             #
#                                                                              #
#  PowerShell differs from bash in ways the checker must respect:              #
#    - Cmdlets and parameters are CASE-INSENSITIVE (Get-Item == get-item).     #
#    - Parameters are whole words behind one dash (-Recurse), not char flags.  #
#    - Parameters may be abbreviated (-Rec) as long as they are unambiguous.   #
#    - Almost every cmdlet has aliases (ls/dir/gci all mean Get-ChildItem),    #
#      and the lab teaches them, so aliases are accepted everywhere.           #
#    - Paths may use \ or /, and a trailing separator is meaningless.          #
#                                                                              #
#  Exercise keys:                                                              #
#    rx   regex that must FULLMATCH the whitespace-normalised input            #
#    cmd  accepted cmdlet name (aliases are added automatically)               #
#    p    required parameters, e.g. ["-Recurse"] (prefix match allowed)        #
#    a    required positional arguments                                        #
#    has  required substrings (case-insensitive)                               #
#    pipe require at least one `|`                                             #
# --------------------------------------------------------------------------- #

# Canonical cmdlet -> the aliases the lab says you may use instead.
ALIASES: dict[str, set[str]] = {
    "get-childitem": {"ls", "dir", "gci"},
    "set-location": {"cd", "sl", "chdir"},
    "get-location": {"pwd", "gl"},
    "push-location": {"pushd"},
    "pop-location": {"popd"},
    "new-item": {"ni"},
    "copy-item": {"cp", "copy", "cpi"},
    "move-item": {"mv", "move", "mi"},
    "remove-item": {"rm", "del", "erase", "ri", "rd", "rmdir"},
    "rename-item": {"ren", "rni"},
    "get-item": {"gi"},
    "get-content": {"cat", "type", "gc"},
    "set-content": {"sc"},
    "add-content": {"ac"},
    "write-output": {"echo", "write"},
    "clear-host": {"cls", "clear"},
    "get-process": {"ps", "gps"},
    "stop-process": {"kill", "spps"},
    "start-process": {"start", "saps"},
    "invoke-item": {"ii"},
    "get-help": {"man", "help"},
    "get-command": {"gcm"},
    "get-alias": {"gal"},
    "get-member": {"gm"},
    "where-object": {"where", "?"},
    "select-object": {"select"},
    "sort-object": {"sort"},
    "measure-object": {"measure"},
    "select-string": {"sls"},
    "format-table": {"ft"},
    "format-list": {"fl"},
    "group-object": {"group"},
    "invoke-webrequest": {"iwr", "curl", "wget"},
    "invoke-restmethod": {"irm"},
    "out-file": set(),
    "tee-object": {"tee"},
}


def _accepted_names(want: str) -> set[str]:
    """All spellings that count as `want`: itself, its aliases, or — if an
    alias was given as the canonical form — the real cmdlet too."""
    w = want.lower()
    names = {w}
    if w in ALIASES:
        names |= ALIASES[w]
    for canon, al in ALIASES.items():
        if w in al:
            names.add(canon)
            names |= al
    return names


def _clean(tok: str) -> str:
    return tok.strip().strip('"').strip("'")


def _norm_path(s: str) -> str:
    """Windows paths are case-insensitive and \\ == /; a trailing slash means
    nothing. Normalise so C:\\Users\\Bill\\ == c:/users/bill."""
    return _clean(s).replace("\\", "/").rstrip("/").lower()


def _split_tokens(norm: str) -> list[str]:
    """Split on whitespace but keep "quoted strings" together."""
    return [t for t in re.findall(r'"[^"]*"|\'[^\']*\'|\S+', norm) if t]


def _parse(norm: str):
    toks = _split_tokens(norm)
    cmd = toks[0].lower() if toks else ""
    params: list[str] = []
    args: list[str] = []
    for t in toks[1:]:
        if re.fullmatch(r"-[A-Za-z][A-Za-z0-9]*", t):
            params.append(t.lower())
        else:
            args.append(t)
    return cmd, params, args


def _param_present(required: str, got: list[str]) -> bool:
    """PowerShell accepts unambiguous abbreviations: -Rec matches -Recurse.
    So the user's parameter need only be a prefix of what we asked for."""
    r = required.lower()
    return any(r == g or r.startswith(g) and len(g) > 2 for g in got)


def check(exr: dict, raw: str) -> bool:
    norm = " ".join(raw.strip().split())
    if not norm:
        return False
    if "rx" in exr:
        return re.fullmatch(exr["rx"], norm, re.IGNORECASE) is not None
    if exr.get("pipe") and "|" not in norm:
        return False

    # validate against the first segment of a pipeline unless told otherwise
    head = norm.split("|")[0].strip() if exr.get("pipe") else norm
    cmd, params, args = _parse(head)

    want = exr.get("cmd")
    if want:
        wants = want if isinstance(want, (list, tuple, set)) else [want]
        ok = set()
        for w in wants:
            ok |= _accepted_names(w)
        if cmd not in ok:
            return False
    for req in exr.get("p", []):
        if not _param_present(req, params):
            return False
    norm_args = [_norm_path(a) for a in args]
    for req in exr.get("a", []):
        if _norm_path(req) not in norm_args:
            return False
    low = norm.lower()
    for sub in exr.get("has", []):
        if sub.lower() not in low:
            return False
    return True


# --------------------------------------------------------------------------- #
#  Content — every cmdlet from the lab, one scenario each, themed by zone.     #
#  s=scenario, sol=canonical answer, e=explanation, o=simulated output.        #
# --------------------------------------------------------------------------- #
def ex(s, sol, e, o=None, **kw):
    d = {"s": s, "sol": sol, "e": e}
    if o is not None:
        d["o"] = o
    d.update(kw)
    return d


HOME = f"C:\\Users\\{PSUSER}"

LEVELS = [
    # ----------------------------------------------------------------- 1 --- #
    {
        "id": 1, "title": "The Verb-Noun Gate", "rank": "Prompt Initiate",
        "sub": "Aliases & first contact — every cmdlet is a Verb-Noun pair.",
        "ex": [
            ex("The Gate demands you speak its true name. `ls` is only a nickname — "
               "reveal what the alias ls actually maps to.",
               "Get-Alias ls",
               "Get-Alias shows the real cmdlet behind a shortcut. ls -> Get-ChildItem.",
               o="CommandType  Name              Definition\n"
                 "-----------  ----              ----------\n"
                 "Alias        ls -> Get-ChildItem",
               cmd="Get-Alias", a=["ls"]),
            ex("Clear the cluttered chamber — wipe the console screen.",
               "Clear-Host", "Clear-Host wipes the screen. Aliases: cls, clear.",
               cmd="Clear-Host"),
            ex("Speak a greeting into the void: output the text Hello.",
               'Write-Output "Hello"',
               "Write-Output sends text down the pipeline. Alias: echo.",
               o="Hello", cmd="Write-Output", has=["hello"]),
            ex("Ask the Gate which PowerShell version you carry.",
               "$PSVersionTable",
               "$PSVersionTable is an automatic variable holding version info.",
               o="Name                           Value\n"
                 "----                           -----\n"
                 "PSVersion                      7.4.1\n"
                 "PSEdition                      Core",
               rx=r"\$PSVersionTable"),
            ex("Summon the identity of your host shell.",
               "Get-Host", "Get-Host describes the program hosting PowerShell.",
               cmd="Get-Host"),
            ex("The old world still answers. Show the current date and time.",
               "Get-Date", "Get-Date returns a full .NET DateTime object.",
               o="Tuesday, 24 June 2026 16:00:00", cmd="Get-Date"),
        ],
    },
    # ----------------------------------------------------------------- 2 --- #
    {
        "id": 2, "title": "The Wayfinder's Drive", "rank": "Path Seeker",
        "sub": "Navigation — every filesystem is a drive, every drive a map.",
        "ex": [
            ex("You wake somewhere in C:\\ with no bearings. Print your current "
               "location.",
               "Get-Location", "Get-Location = pwd. Your 'you are here' pin.",
               o=f"Path\n----\n{HOME}", cmd="Get-Location"),
            ex("List what lies in this directory.",
               "Get-ChildItem", "Get-ChildItem = ls/dir. Lists files and folders.",
               o="Mode    LastWriteTime      Length Name\n"
                 "----    -------------      ------ ----\n"
                 "d----   24/06/2026 10:00          Documents\n"
                 "-a---   24/06/2026 09:30    1024  notes.txt",
               cmd="Get-ChildItem"),
            ex("Some items are concealed. List the hidden ones too.",
               "Get-ChildItem -Hidden",
               "-Hidden reveals hidden items. (-Force shows them alongside normal ones.)",
               cmd="Get-ChildItem", p=["-Hidden"]),
            ex("You need everything beneath you, not just this floor. List all items "
               "recursively through every subdirectory.",
               "Get-ChildItem -Recurse",
               "-Recurse walks down through all subdirectories.",
               cmd="Get-ChildItem", p=["-Recurse"]),
            ex("Enter the chamber named Documents.",
               "Set-Location Documents", "Set-Location = cd. Give it the target path.",
               cmd="Set-Location", a=["Documents"]),
            ex("A dead end. Step back up to the parent directory.",
               "Set-Location ..", "'..' always means one level up.",
               cmd="Set-Location", a=[".."]),
            ex("Teleport home in one move.",
               "Set-Location ~", "~ is your home directory, same as on Linux.",
               cmd="Set-Location", a=["~"]),
            ex("Descend to the very root of the C drive.",
               "Set-Location C:\\", "C:\\ is the root of the drive.",
               rx=r"(set-location|cd|sl|chdir)\s+c:[\\/]?"),
            ex("Mark this spot before you wander — save your location and move to "
               "C:\\Temp in one command.",
               "Push-Location C:\\Temp",
               "Push-Location remembers where you were, then moves you.",
               cmd="Push-Location", a=["C:\\Temp"]),
            ex("Return to the spot you marked.",
               "Pop-Location", "Pop-Location snaps back to your pushed location.",
               cmd="Pop-Location"),
        ],
    },
    # ----------------------------------------------------------------- 3 --- #
    {
        "id": 3, "title": "The Item Forge", "rank": "Item Smith",
        "sub": "Files & folders — New-, Copy-, Move-, Remove-. One verb pattern.",
        "ex": [
            ex("Forge an empty scroll named notes.txt.",
               "New-Item -ItemType File notes.txt",
               "New-Item builds things; -ItemType File makes it a file.",
               cmd="New-Item", p=["-ItemType"], has=["file", "notes.txt"]),
            ex("Forge a chamber (folder) named Projects using New-Item.",
               "New-Item -ItemType Directory Projects",
               "-ItemType Directory makes a folder.",
               cmd="New-Item", p=["-ItemType"], has=["directory", "projects"]),
            ex("The smith's shortcut: make a folder named PSLab without New-Item.",
               "mkdir PSLab", "mkdir is a shortcut for New-Item -ItemType Directory.",
               cmd="mkdir", a=["PSLab"]),
            ex("Duplicate the scroll file.txt as backup.txt.",
               "Copy-Item file.txt backup.txt", "Copy-Item source destination.",
               cmd="Copy-Item", a=["file.txt", "backup.txt"]),
            ex("Copy the whole src folder — and everything inside it — to dst.",
               "Copy-Item src dst -Recurse",
               "-Recurse is required to copy a folder's contents, not just the folder.",
               cmd="Copy-Item", p=["-Recurse"], has=["src", "dst"]),
            ex("Move old.txt so it becomes new.txt.",
               "Move-Item old.txt new.txt",
               "Move-Item both moves and renames — same cmdlet.",
               cmd="Move-Item", a=["old.txt", "new.txt"]),
            ex("Rename report.txt to final.txt without moving it.",
               "Rename-Item report.txt final.txt",
               "Rename-Item is the explicit rename verb.",
               cmd="Rename-Item", a=["report.txt", "final.txt"]),
            ex("Destroy the file file.txt.",
               "Remove-Item file.txt",
               "Remove-Item deletes. Note: it BYPASSES the Recycle Bin.",
               cmd="Remove-Item", a=["file.txt"]),
            ex("Destroy the folder oldstuff and everything within it.",
               "Remove-Item oldstuff -Recurse",
               "-Recurse deletes the contents too. Add -Force for read-only items.",
               cmd="Remove-Item", p=["-Recurse"], a=["oldstuff"]),
            ex("A protected, read-only file refuses to die. Force-delete locked.txt.",
               "Remove-Item locked.txt -Force",
               "-Force overrides read-only and hidden protections.",
               cmd="Remove-Item", p=["-Force"], a=["locked.txt"]),
            ex("Before you delete, be certain. Preview what removing temp -Recurse "
               "WOULD do, without deleting anything.",
               "Remove-Item temp -Recurse -WhatIf",
               "-WhatIf is the safety net: it shows the action but performs nothing.",
               cmd="Remove-Item", p=["-WhatIf"], a=["temp"]),
            ex("Does the path C:\\Users\\Admin\\file.txt actually exist? Ask for a "
               "True/False answer.",
               "Test-Path C:\\Users\\Admin\\file.txt",
               "Test-Path returns a boolean — perfect for scripts.",
               o="True", cmd="Test-Path", has=["file.txt"]),
            ex("Inspect the details of a single item named notes.txt.",
               "Get-Item notes.txt", "Get-Item fetches one item's object.",
               cmd="Get-Item", a=["notes.txt"]),
        ],
    },
    # ----------------------------------------------------------------- 4 --- #
    {
        "id": 4, "title": "The Hall of Contents", "rank": "Content Reader",
        "sub": "Reading & writing files — Get-, Set-, Add-, Out-.",
        "ex": [
            ex("Read the whole scroll notes.txt aloud.",
               "Get-Content notes.txt", "Get-Content = cat/type. Prints file contents.",
               o="I am learning PowerShell!", cmd="Get-Content", a=["notes.txt"]),
            ex("A huge log. Show only its first 10 lines.",
               "Get-Content app.log -Head 10",
               "-Head N takes the first N lines (like Linux head).",
               cmd="Get-Content", p=["-Head"], a=["app.log"]),
            ex("Show only the LAST 10 lines of app.log.",
               "Get-Content app.log -Tail 10",
               "-Tail N takes the final N lines (like Linux tail).",
               cmd="Get-Content", p=["-Tail"], a=["app.log"]),
            ex("The log is still being written. Follow it live as it grows.",
               "Get-Content app.log -Wait",
               "-Wait keeps the file open and streams new lines (like tail -f).",
               cmd="Get-Content", p=["-Wait"], a=["app.log"]),
            ex("Inscribe the words Hello into notes.txt, replacing whatever was there.",
               'Set-Content notes.txt "Hello"',
               "Set-Content OVERWRITES the file with new content.",
               cmd="Set-Content", has=["notes.txt", "hello"]),
            ex("Add the line More text to the end of notes.txt WITHOUT erasing it.",
               'Add-Content notes.txt "More text"',
               "Add-Content appends; Set-Content would have wiped the file.",
               cmd="Add-Content", has=["notes.txt", "more text"]),
            ex("Capture a full process list into the file procs.txt using Out-File.",
               "Get-Process | Out-File procs.txt",
               "Out-File writes pipeline output to a file.",
               pipe=True, cmd="Get-Process", has=["out-file", "procs.txt"]),
            ex("Redirect the current date into date.txt using the shortcut operator.",
               "Get-Date > date.txt", "> redirects and overwrites, like in bash.",
               rx=r"get-date\s*>\s*date\.txt"),
            ex("Append the date onto the end of log.txt using the shortcut operator.",
               "Get-Date >> log.txt", ">> redirects and appends.",
               rx=r"get-date\s*>>\s*log\.txt"),
            ex("Open notes.txt in Notepad to edit it by hand.",
               "notepad notes.txt", "Windows' built-in editor, launched from the shell.",
               cmd="notepad", a=["notes.txt"]),
            ex("Open report.docx in whatever application Windows associates with it.",
               "Invoke-Item report.docx",
               "Invoke-Item opens an item with its default handler (like double-click).",
               cmd="Invoke-Item", a=["report.docx"]),
        ],
    },
    # ----------------------------------------------------------------- 5 --- #
    {
        "id": 5, "title": "The Machine Oracle", "rank": "System Diviner",
        "sub": "System information — interrogate the machine itself.",
        "ex": [
            ex("Name yourself: print your Windows username from the environment.",
               "$env:USERNAME", "$env: exposes environment variables.",
               o=PSUSER, rx=r"\$env:USERNAME"),
            ex("Name your machine.",
               "$env:COMPUTERNAME", "The machine's hostname, from the environment.",
               o="DESKTOP-XYZ", rx=r"\$env:COMPUTERNAME"),
            ex("Print the full path to your home folder from the environment.",
               "$env:USERPROFILE", "$env:USERPROFILE is your home directory path.",
               o=HOME, rx=r"\$env:USERPROFILE"),
            ex("Demand a full report on this computer.",
               "Get-ComputerInfo", "Get-ComputerInfo returns a large system report.",
               cmd="Get-ComputerInfo"),
            ex("That report is enormous. Pipe it so only OsName and OsVersion show.",
               "Get-ComputerInfo | Select-Object OsName,OsVersion",
               "Select-Object picks properties out of an object.",
               pipe=True, cmd="Get-ComputerInfo", has=["select-object", "osname"]),
            ex("Show every drive with its used and free space.",
               "Get-PSDrive", "Get-PSDrive lists drives, including free space.",
               o="Name  Used(GB)  Free(GB)  Root\n"
                 "----  --------  --------  ----\n"
                 "C         45.2     204.8  C:\\",
               cmd="Get-PSDrive"),
            ex("Narrow that to the C drive only.",
               "Get-PSDrive C", "Pass the drive letter as an argument.",
               cmd="Get-PSDrive", a=["C"]),
            ex("Show information about the disk volumes.",
               "Get-Volume", "Get-Volume reports volume-level disk info.",
               cmd="Get-Volume"),
            ex("Interrogate the RAM modules using the CIM instance for physical memory.",
               "Get-CimInstance Win32_PhysicalMemory",
               "Get-CimInstance queries WMI/CIM classes for deep hardware info.",
               cmd="Get-CimInstance", has=["win32_physicalmemory"]),
            ex("Inspect the physical disks installed in the machine.",
               "Get-PhysicalDisk", "Get-PhysicalDisk reports the real hardware disks.",
               cmd="Get-PhysicalDisk"),
            ex("Fall back to the old world: run the legacy CMD system report.",
               "systeminfo", "systeminfo is a classic CMD tool that still works.",
               cmd="systeminfo"),
        ],
    },
    # ----------------------------------------------------------------- 6 --- #
    {
        "id": 6, "title": "The Warden's Ledger", "rank": "ACL Warden",
        "sub": "Users & permissions — Windows guards with ACLs, not rwx.",
        "ex": [
            ex("State your full identity, domain included.",
               "whoami", "whoami prints DOMAIN\\User.",
               o=f"desktop-xyz\\{USER}", cmd="whoami"),
            ex("List every group your account belongs to.",
               "whoami /groups", "/groups expands your group memberships.",
               cmd="whoami", has=["/groups"]),
            ex("Summon the roll of all local user accounts.",
               "Get-LocalUser", "Get-LocalUser lists local accounts.",
               o="Name    Enabled  Description\n----    -------  -----------\n"
                 f"{PSUSER}  True     Primary account",
               cmd="Get-LocalUser"),
            ex("List all local groups on the machine.",
               "Get-LocalGroup", "Get-LocalGroup lists the local security groups.",
               cmd="Get-LocalGroup"),
            ex("Create a new local user named Bob.",
               'New-LocalUser -Name "Bob"', "New-LocalUser creates an account.",
               cmd="New-LocalUser", has=["bob"]),
            ex("Raise Bob to the Administrators group.",
               'Add-LocalGroupMember -Group "Administrators" -Member "Bob"',
               "Add-LocalGroupMember needs both -Group and -Member.",
               cmd="Add-LocalGroupMember", has=["administrators", "bob"]),
            ex("Read the permission ledger (ACL) on the file secret.txt.",
               "Get-Acl secret.txt", "Get-Acl returns the Access Control List object.",
               cmd="Get-Acl", a=["secret.txt"]),
            ex("You have edited an ACL object held in $acl. Apply it back onto "
               "secret.txt.",
               "Set-Acl secret.txt $acl",
               "Get-Acl reads permissions; Set-Acl writes them back.",
               cmd="Set-Acl", has=["secret.txt", "$acl"]),
            ex("Inspect permissions on C:\\MyFolder with the legacy Windows tool.",
               "icacls C:\\MyFolder", "icacls is the classic ACL tool, still useful.",
               cmd="icacls", a=["C:\\MyFolder"]),
            ex("You need elevation. Launch a new PowerShell as Administrator, "
               "triggering the UAC prompt.",
               "Start-Process powershell -Verb RunAs",
               "-Verb RunAs asks Windows to elevate the process.",
               cmd="Start-Process", p=["-Verb"], has=["runas"]),
        ],
    },
    # ----------------------------------------------------------------- 7 --- #
    {
        "id": 7, "title": "The Process Hunt", "rank": "Process Hunter",
        "sub": "Processes & services — see them, start them, end them.",
        "ex": [
            ex("Reveal every process running on the machine.",
               "Get-Process", "Get-Process = ps. Lists running processes as objects.",
               o="Handles  NPM(K)  PM(K)   WS(K)  CPU(s)   Id  ProcessName\n"
                 "-------  ------  -----   -----  ------   --  -----------\n"
                 "   2345     112  89432   95210   12.50 4521  chrome",
               cmd="Get-Process"),
            ex("Track one quarry by name: find the chrome process.",
               "Get-Process -Name chrome", "-Name filters to a specific process.",
               cmd="Get-Process", p=["-Name"], has=["chrome"]),
            ex("Rank the processes by CPU, greediest first.",
               "Get-Process | Sort-Object CPU -Descending",
               "Sort-Object orders pipeline objects by a property.",
               pipe=True, cmd="Get-Process", has=["sort-object", "cpu"]),
            ex("Notepad has frozen. Stop it by name.",
               "Stop-Process -Name notepad", "Stop-Process = kill. By name here.",
               cmd="Stop-Process", p=["-Name"], has=["notepad"]),
            ex("Stop the process whose ID is 1234.",
               "Stop-Process -Id 1234", "-Id targets one specific process ID.",
               cmd="Stop-Process", p=["-Id"], has=["1234"]),
            ex("It refuses to die. Force-kill the process named app.",
               "Stop-Process -Name app -Force",
               "-Force terminates without asking for confirmation.",
               cmd="Stop-Process", p=["-Force"], has=["app"]),
            ex("Launch Notepad from the shell.",
               "Start-Process notepad", "Start-Process launches a program.",
               cmd="Start-Process", a=["notepad"]),
            ex("Run setup.exe and BLOCK until it finishes before continuing.",
               "Start-Process setup.exe -Wait",
               "-Wait pauses your script until the process exits.",
               cmd="Start-Process", p=["-Wait"], a=["setup.exe"]),
            ex("List the background services Windows is running.",
               "Get-Service", "Services are long-running background programs.",
               cmd="Get-Service"),
            ex("The print spooler is misbehaving. Restart the Spooler service.",
               "Restart-Service -Name Spooler",
               "Restart-Service stops then starts a service in one step.",
               cmd="Restart-Service", has=["spooler"]),
            ex("Stop the Spooler service outright.",
               "Stop-Service -Name Spooler", "Stop-Service halts a running service.",
               cmd="Stop-Service", has=["spooler"]),
        ],
    },
    # ----------------------------------------------------------------- 8 --- #
    {
        "id": 8, "title": "The Signal Tower", "rank": "Net Ranger",
        "sub": "Networking — reach across the wire and prove the path.",
        "ex": [
            ex("Show every IP address bound to this machine.",
               "Get-NetIPAddress", "Get-NetIPAddress lists configured IPs.",
               cmd="Get-NetIPAddress"),
            ex("List the network adapters themselves.",
               "Get-NetAdapter", "Get-NetAdapter is the Windows answer to `ip a`.",
               cmd="Get-NetAdapter"),
            ex("Send a ping to google.com to prove it answers.",
               "Test-Connection google.com", "Test-Connection is PowerShell's ping.",
               o="Source  Destination  Bytes  Time(ms)\n"
                 "------  -----------  -----  --------\n"
                 "DESKTOP google.com      32        11",
               cmd="Test-Connection", a=["google.com"]),
            ex("Ping google.com exactly 4 times, then stop.",
               "Test-Connection google.com -Count 4",
               "-Count limits how many echo requests are sent.",
               cmd="Test-Connection", p=["-Count"], a=["google.com"]),
            ex("Prove that HTTPS (port 443) is reachable on google.com.",
               "Test-NetConnection google.com -Port 443",
               "Test-NetConnection tests an actual TCP port, not just ICMP.",
               o="ComputerName     : google.com\nTcpTestSucceeded : True",
               cmd="Test-NetConnection", p=["-Port"], a=["google.com"]),
            ex("Look up the DNS records for google.com.",
               "Resolve-DnsName google.com", "Resolve-DnsName is nslookup/dig.",
               cmd="Resolve-DnsName", a=["google.com"]),
            ex("Show the TCP connections and listening ports on this machine.",
               "Get-NetTCPConnection", "Get-NetTCPConnection is the modern netstat.",
               cmd="Get-NetTCPConnection"),
            ex("Fetch the page at https://example.com from the command line.",
               "Invoke-WebRequest https://example.com",
               "Invoke-WebRequest is PowerShell's curl/wget.",
               cmd="Invoke-WebRequest", has=["example.com"]),
            ex("Call a JSON API at https://api.example.com and get parsed objects back.",
               "Invoke-RestMethod https://api.example.com",
               "Invoke-RestMethod parses JSON into objects automatically.",
               cmd="Invoke-RestMethod", has=["api.example.com"]),
            ex("A huge ISO needs downloading in the background. Use the BITS "
               "transfer cmdlet with -Source and -Destination.",
               "Start-BitsTransfer -Source https://example.com/big.iso "
               "-Destination C:\\big.iso",
               "Start-BitsTransfer downloads in the background and survives reconnects.",
               cmd="Start-BitsTransfer", p=["-Source", "-Destination"]),
            ex("Fall back to the classics: show full network configuration.",
               "ipconfig /all", "ipconfig still works inside PowerShell.",
               cmd="ipconfig", has=["/all"]),
            ex("Trace the route packets take to google.com.",
               "tracert google.com", "tracert is Windows' traceroute.",
               cmd="tracert", a=["google.com"]),
        ],
    },
    # ----------------------------------------------------------------- 9 --- #
    {
        "id": 9, "title": "The Package Bazaar", "rank": "Package Broker",
        "sub": "winget & Chocolatey — install the world from the terminal.",
        "ex": [
            ex("Search the official Windows package manager for vlc.",
               "winget search vlc", "winget is built into Windows 10/11.",
               o="Name  Id       Version\n----  --       -------\nVLC   VLC.VLC  3.0.20",
               cmd="winget", has=["search", "vlc"]),
            ex("Install the package whose id is VLC.VLC.",
               "winget install VLC.VLC", "Install by package Id for an exact match.",
               cmd="winget", has=["install", "vlc.vlc"]),
            ex("Show the full details of the VLC.VLC package before committing.",
               "winget show VLC.VLC", "winget show describes a package.",
               cmd="winget", has=["show", "vlc.vlc"]),
            ex("Update every installed application in one sweep.",
               "winget upgrade --all",
               "--all upgrades everything winget manages — like apt upgrade.",
               cmd="winget", has=["upgrade", "--all"]),
            ex("List everything winget knows is installed.",
               "winget list", "winget list enumerates installed apps.",
               cmd="winget", has=["list"]),
            ex("Banish VLC from the machine.",
               "winget uninstall VLC.VLC", "uninstall removes an app by Id.",
               cmd="winget", has=["uninstall", "vlc.vlc"]),
            ex("Refresh winget's package source index.",
               "winget source update", "Keeps the catalogue current.",
               cmd="winget", has=["source", "update"]),
            ex("Now the third-party bazaar. Use Chocolatey to install git.",
               "choco install git", "choco is the community package manager.",
               cmd="choco", has=["install", "git"]),
            ex("Search Chocolatey for python.",
               "choco search python", "choco search queries the Chocolatey catalogue.",
               cmd="choco", has=["search", "python"]),
            ex("Upgrade every Chocolatey package at once.",
               "choco upgrade all", "'all' is the magic package name for Chocolatey.",
               cmd="choco", has=["upgrade", "all"]),
        ],
    },
    # ---------------------------------------------------------------- 10 --- #
    {
        "id": 10, "title": "The Pipeline Labyrinth", "rank": "Pipeline Adept",
        "sub": "Searching & filtering — the pipeline carries objects, not text.",
        "ex": [
            ex("Filter the running processes down to those using more than 10 CPU "
               "seconds.",
               "Get-Process | Where-Object CPU -gt 10",
               "Where-Object filters objects on any property. -gt = greater than.",
               pipe=True, cmd="Get-Process", has=["where-object", "cpu", "-gt"]),
            ex("From the process list, show only the Name and CPU columns.",
               "Get-Process | Select-Object Name,CPU",
               "Select-Object picks which properties survive.",
               pipe=True, cmd="Get-Process", has=["select-object", "name"]),
            ex("Take only the first 5 processes from the list.",
               "Get-Process | Select-Object -First 5",
               "-First N truncates the pipeline to N objects.",
               pipe=True, cmd="Get-Process", has=["select-object", "-first"]),
            ex("Hunt the word error inside the file C:\\logs\\app.log.",
               'Select-String "error" C:\\logs\\app.log',
               "Select-String is PowerShell's grep.",
               cmd="Select-String", has=["error", "app.log"]),
            ex("Find every .txt file anywhere beneath your home folder.",
               "Get-ChildItem ~ -Filter *.txt -Recurse",
               "-Filter matches names; -Recurse descends the tree.",
               cmd="Get-ChildItem", p=["-Filter", "-Recurse"], has=["*.txt"]),
            ex("Count the lines in file.txt by piping it into a measuring cmdlet.",
               "Get-Content file.txt | Measure-Object -Line",
               "Measure-Object counts lines/words/characters — PowerShell's wc.",
               pipe=True, cmd="Get-Content", has=["measure-object", "-line"]),
            ex("Group the running processes by their Company property.",
               "Get-Process | Group-Object Company",
               "Group-Object buckets objects by a shared property value.",
               pipe=True, cmd="Get-Process", has=["group-object", "company"]),
            ex("Render the processes as a neat table of Name, CPU and Id.",
               "Get-Process | Format-Table Name,CPU,Id",
               "Format-Table is for display only — never pipe it into more logic.",
               pipe=True, cmd="Get-Process", has=["format-table", "name"]),
            ex("Show every property of the chrome process as a detailed list.",
               "Get-Process -Name chrome | Format-List *",
               "Format-List * dumps all properties, one per line.",
               pipe=True, cmd="Get-Process", has=["format-list"]),
            ex("Open the process list in the interactive grid window.",
               "Get-Process | Out-GridView",
               "Out-GridView pops a sortable, filterable GUI table.",
               pipe=True, cmd="Get-Process", has=["out-gridview"]),
        ],
    },
    # ---------------------------------------------------------------- 11 --- #
    {
        "id": 11, "title": "The Scriptwright's Study", "rank": "Script Weaver",
        "sub": "Variables, pipelines & .ps1 — turn commands into programs.",
        "ex": [
            ex("Bind the name Ada to a variable called name.",
               '$name = "Ada"', "All PowerShell variables start with $.",
               rx=r"\$name\s*=\s*[\"']?Ada[\"']?"),
            ex("Greet using that variable inside a double-quoted string.",
               'Write-Output "Hello, $name!"',
               "Double quotes expand $variables; single quotes do NOT.",
               o=f"Hello, {PSUSER}!", cmd="Write-Output", has=["$name"]),
            ex("Capture the full process list into a variable called procs.",
               "$procs = Get-Process",
               "Any cmdlet's objects can be stored in a variable.",
               rx=r"\$procs\s*=\s*get-process"),
            ex("Store the contents of your home folder in a variable called files.",
               "$files = Get-ChildItem ~",
               "The variable holds real objects, not text.",
               rx=r"\$files\s*=\s*(get-childitem|ls|dir|gci)\s+~"),
            ex("Show the directories PowerShell searches for commands.",
               "$env:PATH", "$env:PATH is the executable search path.",
               rx=r"\$env:PATH"),
            ex("Print the temporary files directory from the environment.",
               "$env:TEMP", "$env:TEMP is where scratch files belong.",
               rx=r"\$env:TEMP"),
            ex("Show where PowerShell itself is installed.",
               "$PSHome", "$PSHome is PowerShell's own install directory.",
               rx=r"\$PSHome"),
            ex("Open a new script file hello.ps1 in Notepad to write it.",
               "notepad hello.ps1", "Scripts are plain text with a .ps1 extension.",
               cmd="notepad", a=["hello.ps1"]),
            ex("Run the script hello.ps1 that sits in your CURRENT folder.",
               ".\\hello.ps1",
               "You must prefix with .\\ — PowerShell will not run scripts from '.' "
               "implicitly, for safety.",
               rx=r"\.[\\/]hello\.ps1"),
            ex("Windows is blocking your scripts. Allow locally-written scripts to "
               "run for your account only.",
               "Set-ExecutionPolicy -Scope CurrentUser RemoteSigned",
               "RemoteSigned: local scripts run, downloaded ones must be signed.",
               cmd="Set-ExecutionPolicy", has=["remotesigned"]),
            ex("Ask the user a question and store the reply in $name.",
               '$name = Read-Host "What is your name?"',
               "Read-Host pauses and reads a line of input.",
               rx=r"\$name\s*=\s*read-host.*"),
        ],
    },
    # ---------------------------------------------------------------- 12 --- #
    {
        "id": 12, "title": "The Library of Verbs", "rank": "Lore Keeper",
        "sub": "Getting help — never memorise what you can look up.",
        "ex": [
            ex("Open the help entry for Get-Process.",
               "Get-Help Get-Process", "Get-Help is PowerShell's man page.",
               cmd="Get-Help", a=["Get-Process"]),
            ex("You need every parameter explained in full for Get-Process.",
               "Get-Help Get-Process -Detailed",
               "-Detailed expands parameter descriptions.",
               cmd="Get-Help", p=["-Detailed"], a=["Get-Process"]),
            ex("Skip the theory — show only practical examples for Get-Process.",
               "Get-Help Get-Process -Examples",
               "-Examples is usually the fastest way to learn a cmdlet.",
               cmd="Get-Help", p=["-Examples"], a=["Get-Process"]),
            ex("Open the official Microsoft docs page for Get-Process in a browser.",
               "Get-Help Get-Process -Online",
               "-Online jumps straight to learn.microsoft.com.",
               cmd="Get-Help", p=["-Online"], a=["Get-Process"]),
            ex("Your help files are stale. Download the latest from Microsoft.",
               "Update-Help", "Update-Help refreshes local help content.",
               cmd="Update-Help"),
            ex("You half-remember a cmdlet with 'process' in the name. Find them all.",
               "Get-Command *process*", "Get-Command searches available commands.",
               cmd="Get-Command", has=["*process*"]),
            ex("List every cmdlet that uses the verb Get.",
               "Get-Command -Verb Get",
               "Cmdlets are Verb-Noun, so you can search either half.",
               cmd="Get-Command", p=["-Verb"], has=["get"]),
            ex("List every cmdlet whose noun relates to File.",
               "Get-Command -Noun *File*", "-Noun searches the second half of the pair.",
               cmd="Get-Command", p=["-Noun"], has=["file"]),
            ex("You have an object and no idea what it can do. Show all properties "
               "and methods of the process objects.",
               "Get-Process | Get-Member",
               "Get-Member is how you explore an unknown object. Indispensable.",
               pipe=True, cmd="Get-Process", has=["get-member"]),
            ex("Build a Get-Process command interactively in a GUI form.",
               "Show-Command Get-Process",
               "Show-Command opens a form with every parameter as a field.",
               cmd="Show-Command", a=["Get-Process"]),
        ],
    },
]

# The Final Trials — Section 13's five guided exercises, chained.
FINAL = {
    "id": 13, "title": "The Final Trials", "rank": "Shell Archmage",
    "sub": "The real lab — chain everything you know into complete tasks.",
    "ex": [
        # Exercise 1
        ex("TRIAL 1 · Explore your system — reveal your username.",
           "$env:USERNAME", "Step 1 of the system-explore lab.",
           rx=r"\$env:USERNAME", group="Trial 1 — Explore Your System"),
        ex("Print the directory you are standing in.",
           "Get-Location", "Step 2.", cmd="Get-Location",
           group="Trial 1 — Explore Your System"),
        ex("List everything in your home folder.",
           "Get-ChildItem ~", "Step 3 — target home with ~.",
           cmd="Get-ChildItem", a=["~"], group="Trial 1 — Explore Your System"),
        ex("Show how much free space remains on the C: drive.",
           "Get-PSDrive C", "Step 4.", cmd="Get-PSDrive", a=["C"],
           group="Trial 1 — Explore Your System"),
        ex("Show your PowerShell version.",
           "$PSVersionTable", "Step 5.", rx=r"\$PSVersionTable",
           group="Trial 1 — Explore Your System"),

        # Exercise 2
        ex("TRIAL 2 · Build a structure — create BOTH ~\\MyPSProject\\src and "
           "~\\MyPSProject\\docs in one command.",
           "mkdir ~\\MyPSProject\\src, ~\\MyPSProject\\docs",
           "Step 1 — mkdir accepts a comma-separated list of paths.",
           rx=r"(mkdir|md|new-item.*)\s+~[\\/]MyPSProject[\\/]src\s*,\s*"
              r"~[\\/]MyPSProject[\\/]docs",
           group="Trial 2 — Build a Folder Structure"),
        ex("Create the file README.txt inside ~\\MyPSProject\\docs.",
           "New-Item -ItemType File ~\\MyPSProject\\docs\\README.txt", "Step 2.",
           cmd="New-Item", p=["-ItemType"],
           has=["file", "mypsproject"], group="Trial 2 — Build a Folder Structure"),
        ex("Write 'My first PowerShell project' into that README.txt.",
           'Set-Content ~\\MyPSProject\\docs\\README.txt "My first PowerShell project"',
           "Step 3 — Set-Content overwrites with your text.",
           cmd="Set-Content", has=["readme.txt", "my first powershell project"],
           group="Trial 2 — Build a Folder Structure"),
        ex("Read the README.txt back to confirm it.",
           "Get-Content ~\\MyPSProject\\docs\\README.txt", "Step 4.",
           cmd="Get-Content", has=["readme.txt"],
           o="My first PowerShell project",
           group="Trial 2 — Build a Folder Structure"),

        # Exercise 3
        ex("TRIAL 3 · Process investigation — list all running processes.",
           "Get-Process", "Step 1.", cmd="Get-Process",
           group="Trial 3 — Process Investigation"),
        ex("Count how many processes are running.",
           "Get-Process | Measure-Object", "Step 2 — pipe into Measure-Object.",
           o="Count : 87", pipe=True, cmd="Get-Process", has=["measure-object"],
           group="Trial 3 — Process Investigation"),
        ex("Find the single process using the most CPU.",
           "Get-Process | Sort-Object CPU -Descending | Select-Object -First 1",
           "Step 3 — sort descending, then take one.",
           pipe=True, cmd="Get-Process",
           has=["sort-object", "cpu", "-desc", "select-object", "-first"],
           group="Trial 3 — Process Investigation"),
        ex("Find any process with chrome in the name, without erroring if none exist.",
           'Get-Process -Name "*chrome*" -ErrorAction SilentlyContinue',
           "Step 4 — -ErrorAction SilentlyContinue swallows the not-found error.",
           cmd="Get-Process", has=["chrome", "silentlycontinue"],
           group="Trial 3 — Process Investigation"),

        # Exercise 4
        ex("TRIAL 4 · Find & search — find all .txt files anywhere under your home.",
           "Get-ChildItem ~ -Filter *.txt -Recurse", "Step 1.",
           cmd="Get-ChildItem", p=["-Filter", "-Recurse"], has=["*.txt"],
           group="Trial 4 — Find and Search"),
        ex("Search for the word PowerShell inside the files of MyPSProject.",
           'Select-String -Path ~\\MyPSProject\\* -Pattern "PowerShell" -Recurse',
           "Step 2 — Select-String with -Path and -Pattern.",
           cmd="Select-String", has=["powershell", "mypsproject"],
           group="Trial 4 — Find and Search"),
        ex("Count how many lines are in that README.txt.",
           "Get-Content ~\\MyPSProject\\docs\\README.txt | Measure-Object -Line",
           "Step 3 — pipe the content into Measure-Object -Line.",
           o="Lines : 1", pipe=True, cmd="Get-Content",
           has=["measure-object", "-line"], group="Trial 4 — Find and Search"),

        # Exercise 5
        ex("TRIAL 5 · Write a script — open ~\\PSLab\\scripts\\sysinfo.ps1 in Notepad.",
           "notepad ~\\PSLab\\scripts\\sysinfo.ps1", "Step 1.",
           cmd="notepad", has=["sysinfo.ps1"],
           group="Trial 5 — Write a Simple Script"),
        ex("Inside it, the first line prints a banner. Write the line that outputs "
           "=== System Info ===",
           'Write-Output "=== System Info ==="', "Step 2.",
           cmd="Write-Output", has=["system info"],
           group="Trial 5 — Write a Simple Script"),
        ex("Add the line that outputs  User: <your username>  using the env variable "
           "inside the string.",
           'Write-Output "User: $env:USERNAME"',
           "Step 3 — double quotes expand $env:USERNAME.",
           cmd="Write-Output", has=["$env:username"],
           group="Trial 5 — Write a Simple Script"),
        ex("Add a line showing the C: drive's Name, Used and Free.",
           "Get-PSDrive C | Select-Object Name,Used,Free", "Step 4.",
           pipe=True, cmd="Get-PSDrive", has=["select-object", "name"],
           group="Trial 5 — Write a Simple Script"),
        ex("Save, close Notepad, and run the script from the current folder.",
           ".\\sysinfo.ps1", "Step 5 — .\\ is required to run a local script.",
           rx=r"\.[\\/](PSLab[\\/]scripts[\\/])?sysinfo\.ps1",
           o="=== System Info ===\nUser: " + PSUSER + "\nComputer: DESKTOP-XYZ",
           group="Trial 5 — Write a Simple Script"),
    ],
}

ALL_LEVELS = LEVELS + [FINAL]
RANKS = ["Blue-Screen Novice"] + [lv["rank"] for lv in ALL_LEVELS]


# --------------------------------------------------------------------------- #
#  Presentation                                                                #
# --------------------------------------------------------------------------- #
def clear():
    if sys.stdout.isatty():
        os.system("cls" if os.name == "nt" else "clear")


def wrap(t, indent=""):
    return "\n".join(textwrap.fill(line, width=76, initial_indent=indent,
                                   subsequent_indent=indent) or line
                     for line in t.split("\n"))


def banner():
    art = r"""
  ____                        ____  _          _ _    ___                  _
 |  _ \ _____      _____ _ __/ ___|| |__   ___| | |  / _ \ _   _  ___  ___| |_
 | |_) / _ \ \ /\ / / _ \ '__\___ \| '_ \ / _ \ | | | | | | | | |/ _ \/ __| __|
 |  __/ (_) \ V  V /  __/ |   ___) | | | |  __/ | | | |_| | |_| |  __/\__ \ |_
 |_|   \___/ \_/\_/ \___|_|  |____/|_| |_|\___|_|_|  \__\_\\__,_|\___||___/\__|
"""
    print(C.BLUE + C.BOLD + art + C.RESET)
    print(C.GREY + "      a Windows PowerShell adventure  ·  " + C.RESET
          + C.CYAN + "⚡ nothing you type is ever executed\n" + C.RESET)


def rank_for(n):
    return RANKS[min(n, len(RANKS) - 1)]


# --------------------------------------------------------------------------- #
#  Progress                                                                    #
# --------------------------------------------------------------------------- #
def load_progress():
    try:
        return json.loads(SAVE.read_text())
    except Exception:
        return {"levels": {}, "total_xp": 0}


def save_progress(p):
    try:
        SAVE.parent.mkdir(parents=True, exist_ok=True)
        SAVE.write_text(json.dumps(p, indent=2))
    except Exception:
        pass


def completed_count(p):
    return sum(1 for v in p.get("levels", {}).values() if v.get("stars", 0) > 0)


def is_unlocked(p, level_id):
    if level_id == 1:
        return True
    return p.get("levels", {}).get(str(level_id - 1), {}).get("stars", 0) > 0


# --------------------------------------------------------------------------- #
#  Gameplay                                                                    #
# --------------------------------------------------------------------------- #
def ask(prompt):
    try:
        return input(prompt)
    except (KeyboardInterrupt, EOFError):
        return "quit"


def play_exercise(exr, idx, total):
    print()
    print(C.GREY + f"  [{idx}/{total}]" + C.RESET + "  "
          + C.DIM + "type your cmdlet · " + C.RESET
          + C.YELLOW + "hint" + C.RESET + C.DIM + " · " + C.RESET
          + C.YELLOW + "skip" + C.RESET + C.DIM + " · " + C.RESET
          + C.YELLOW + "quit" + C.RESET)
    print(C.WHITE + C.BOLD + wrap("  ⚡ " + exr["s"]) + C.RESET)

    tries = 0
    used_hint = False
    while True:
        raw = ask(C.BLUE + f"\n  PS {HOME}" + C.CYAN + "> " + C.RESET)
        low = raw.strip().lower()

        if low == "quit":
            return "quit", 0
        if low == "skip":
            print(C.YELLOW + "  ↳ skipped. The answer was: " + C.BOLD
                  + exr["sol"] + C.RESET)
            print(C.GREY + wrap("     " + exr["e"]) + C.RESET)
            return "skip", 0
        if low == "hint":
            used_hint = True
            print(C.YELLOW + "  💡 " + wrap(exr["e"], "").lstrip() + C.RESET)
            first = exr["sol"].split()[0]
            print(C.YELLOW + f"     Starts with:  {C.BOLD}{first}{C.RESET}")
            continue

        tries += 1
        if check(exr, raw):
            if tries == 1 and not used_hint:
                xp, tag = 10, C.GREEN + "PERFECT +10 XP"
            elif used_hint:
                xp, tag = 6, C.GREEN + "CORRECT (hint) +6 XP"
            else:
                xp, tag = 7, C.GREEN + "CORRECT +7 XP"
            print(C.GREEN + C.BOLD + "  ✓ " + tag + C.RESET)
            if exr.get("o"):
                print(C.GREY + "  ┌─ simulated output " + "─" * 40 + C.RESET)
                for ln in exr["o"].split("\n"):
                    print(C.GREY + "  │ " + C.RESET + C.WHITE + ln + C.RESET)
                print(C.GREY + "  └" + "─" * 59 + C.RESET)
            print(C.DIM + wrap("     " + exr["e"]) + C.RESET)
            return "ok", xp

        if tries >= 3:
            print(C.RED + "  ✗ Not quite. The answer was: " + C.BOLD
                  + exr["sol"] + C.RESET)
            print(C.GREY + wrap("     " + exr["e"]) + C.RESET)
            return "skip", 0
        print(C.RED + f"  ✗ Not it (try {tries}/3). "
              + C.DIM + "Type 'hint' for a nudge." + C.RESET)


def play_level(level, p, endless=False):
    clear()
    banner()
    print(C.MAGENTA + C.BOLD + f"  ⟪ Zone {level['id']} · {level['title']} ⟫"
          + C.RESET)
    print(C.GREY + wrap("  " + level["sub"]) + C.RESET)
    print(C.GREY + "  " + "─" * 58 + C.RESET)

    exercises = list(level["ex"])
    if endless:
        random.shuffle(exercises)

    total = len(exercises)
    xp = 0
    perfects = 0
    last_group = None
    for i, exr in enumerate(exercises, 1):
        if exr.get("group") and exr["group"] != last_group and not endless:
            last_group = exr["group"]
            print("\n" + C.BLUE + C.BOLD + "  ▶ " + last_group + C.RESET)
        result, gained = play_exercise(exr, i, total)
        if result == "quit":
            print(C.YELLOW + "\n  Progress saved. Come back anytime, "
                  + PSUSER + ". ⚡" + C.RESET)
            p["total_xp"] = p.get("total_xp", 0) + xp
            save_progress(p)
            return "quit"
        xp += gained
        if gained == 10:
            perfects += 1

    stars = 3 if perfects >= total * 0.9 else 2 if perfects >= total * 0.6 else 1
    p["total_xp"] = p.get("total_xp", 0) + xp
    if not endless:
        rec = p["levels"].get(str(level["id"]), {})
        rec["stars"] = max(rec.get("stars", 0), stars)
        rec["best_xp"] = max(rec.get("best_xp", 0), xp)
        p["levels"][str(level["id"])] = rec
    save_progress(p)

    print("\n" + C.GREEN + C.BOLD + "  ═══ Zone cleared! ═══" + C.RESET)
    print(f"  XP this run: {C.BOLD}{xp}{C.RESET}    "
          f"Perfect answers: {C.BOLD}{perfects}/{total}{C.RESET}")
    print("  Rating: " + C.YELLOW + "★" * stars + C.GREY + "☆" * (3 - stars)
          + C.RESET)
    if not endless:
        print("  Rank: " + C.MAGENTA + C.BOLD + rank_for(completed_count(p))
              + C.RESET + f"    Total XP: {C.BOLD}{p['total_xp']}{C.RESET}")
        nxt = level["id"] + 1
        if any(l["id"] == nxt for l in ALL_LEVELS):
            print(C.CYAN + f"  🔓 Zone {nxt} unlocked!" + C.RESET)
        else:
            print(C.CYAN + "  🏆 Every zone cleared — you are a " + C.BOLD
                  + "Shell Archmage" + C.RESET + C.CYAN
                  + "! Try Endless Practice to stay sharp." + C.RESET)
    ask(C.GREY + "\n  press Enter to continue…" + C.RESET)
    return "done"


def endless_mode(p):
    pool = []
    for lv in ALL_LEVELS:
        if p["levels"].get(str(lv["id"]), {}).get("stars", 0) > 0:
            pool += lv["ex"]
    if not pool:
        pool = LEVELS[0]["ex"]
    fake = {"id": 0, "title": "Endless Practice", "rank": "",
            "sub": "Shuffled drills from every zone you have unlocked.",
            "ex": random.sample(pool, min(15, len(pool)))}
    play_level(fake, p, endless=True)


# --------------------------------------------------------------------------- #
#  CLASSROOM — the guided walkthrough.                                          #
#  Purely additive: teaches each cmdlet the way the lab document does           #
#  (what it is · why · syntax · worked example · gotcha), then lets you type    #
#  it once to build muscle memory. Nothing here touches the challenge.          #
#  Keys: c=cmdlet, n=full name, w=what it does, syn=syntax, demo=type-this,     #
#        o=sample output, tip=💡, warn=⚠                                        #
# --------------------------------------------------------------------------- #
def card(c, n, w, syn=None, demo=None, o=None, tip=None, warn=None):
    d = {"c": c, "n": n, "w": w}
    for k, v in (("syn", syn), ("demo", demo), ("o", o),
                 ("tip", tip), ("warn", warn)):
        if v is not None:
            d[k] = v
    return d


LESSONS = [
    {
        "id": 1, "title": "Verb-Noun & Aliases",
        "sub": "Every cmdlet is a Verb-Noun pair. Learn the pattern, not the list.",
        "intro": "PowerShell is not bash. Every command is a cmdlet named "
                 "Verb-Noun — Get-Process, Stop-Service, New-Item. Once you know the "
                 "verbs (Get, Set, New, Remove, Start, Stop) and the nouns, you can "
                 "guess cmdlets you have never seen. The familiar Linux/CMD names still "
                 "work, but they are only aliases pointing at the real cmdlet.",
        "cards": [
            card("Get-Alias", "Get-Alias",
                 "Reveals the real cmdlet hiding behind a short alias.",
                 syn="Get-Alias <alias>", demo="Get-Alias ls",
                 o="CommandType  Name              Definition\n"
                   "Alias        ls -> Get-ChildItem",
                 tip="ls, dir and gci are all aliases for Get-ChildItem. The alias is "
                     "for typing; the cmdlet is for scripts other people must read."),
            card("Clear-Host", "Clear-Host", "Clears the console screen.",
                 syn="Clear-Host", demo="Clear-Host",
                 tip="Aliases: cls (from CMD) and clear (from Linux). Both work."),
            card("Write-Output", "Write-Output",
                 "Sends text or objects down the pipeline.",
                 syn='Write-Output "<text>"', demo='Write-Output "Hello"', o="Hello",
                 tip="Alias: echo. Unlike bash's echo, this emits an OBJECT, which the "
                     "next command in the pipeline can inspect."),
            card("$PSVersionTable", "$PSVersionTable",
                 "An automatic variable holding the PowerShell version and edition.",
                 syn="$PSVersionTable", demo="$PSVersionTable",
                 o="Name                           Value\n"
                   "PSVersion                      7.4.1\n"
                   "PSEdition                      Core",
                 tip="Worth checking first on any machine: Windows PowerShell 5.1 and "
                     "PowerShell 7 differ in what cmdlets exist."),
            card("Verb-Noun", "The naming rule",
                 "Verbs are a controlled list; nouns are the thing acted on.",
                 syn="<Verb>-<Noun>",
                 tip="Get reads, Set changes, New creates, Remove deletes, Start/Stop "
                     "control. Guessing 'Get-Service' or 'Stop-Service' works because "
                     "the pattern is enforced, not stylistic."),
            card("Cmdlets are case-insensitive", "Case",
                 "get-childitem, Get-ChildItem and GET-CHILDITEM are all identical.",
                 syn="(any casing)",
                 tip="Unlike bash, which is strictly case-sensitive. Convention is "
                     "PascalCase for readability, not correctness."),
        ],
        "recap": "Cmdlets are Verb-Noun, case-insensitive, and the Linux/CMD names you "
                 "know are aliases. Learn the verbs and you can predict the cmdlets.",
    },
    {
        "id": 2, "title": "Navigation",
        "sub": "Every filesystem is a drive, every drive a map.",
        "intro": "Navigation mirrors bash, but with full cmdlet names — and one thing "
                 "bash does not have: a location stack you can push and pop.",
        "cards": [
            card("Get-Location", "Get-Location",
                 "Shows the directory you are currently in.",
                 syn="Get-Location", demo="Get-Location",
                 o="Path\n----\nC:\\Users\\" + PSUSER + "",
                 tip="Alias: pwd."),
            card("Set-Location", "Set-Location", "Moves you to another directory.",
                 syn="Set-Location <path>", demo="Set-Location C:\\Users",
                 tip="Aliases: cd, chdir, sl."),
            card("Set-Location ..", "Set-Location — up", "Moves up one level.",
                 syn="Set-Location ..", demo="Set-Location ..",
                 tip="PowerShell accepts both \\ and / as separators, so "
                     "Set-Location ../Documents works too."),
            card("Set-Location ~", "Set-Location — home",
                 "Jumps to your home folder.", syn="Set-Location ~",
                 demo="Set-Location ~", tip="~ expands to C:\\Users\\" + PSUSER + "."),
            card("Set-Location C:\\", "Set-Location — drive root",
                 "Jumps to the root of a drive.",
                 syn="Set-Location <drive>:\\", demo="Set-Location C:\\"),
            card("Get-ChildItem", "Get-ChildItem",
                 "Lists the files and folders in a directory.",
                 syn="Get-ChildItem [path]", demo="Get-ChildItem",
                 o="Mode   LastWriteTime      Length Name\n"
                   "d----  24/06/2026 10:00          Documents\n"
                   "-a---  24/06/2026 10:00    1234  notes.txt",
                 tip="Aliases: ls, dir, gci."),
            card("Get-ChildItem -Hidden", "Get-ChildItem — hidden",
                 "Includes hidden items in the listing.",
                 syn="Get-ChildItem -Hidden", demo="Get-ChildItem -Hidden",
                 tip="Windows marks files hidden with an attribute; unlike Linux there "
                     "is no leading-dot convention."),
            card("Get-ChildItem -Recurse", "Get-ChildItem — recursive",
                 "Lists everything in this folder and all subfolders.",
                 syn="Get-ChildItem -Recurse", demo="Get-ChildItem -Recurse",
                 tip="Parameters can be shortened while unambiguous: -Rec works."),
            card("Push-Location", "Push-Location",
                 "Moves somewhere, remembering where you came from.",
                 syn="Push-Location <path>", demo="Push-Location C:\\Temp",
                 tip="Alias: pushd."),
            card("Pop-Location", "Pop-Location",
                 "Returns to the location you last pushed from.",
                 syn="Pop-Location", demo="Pop-Location",
                 tip="Alias: popd. Push/Pop is a stack — ideal in scripts that must "
                     "wander off and then put you back exactly where you started."),
        ],
        "recap": "Get-Location/Set-Location are pwd/cd, Get-ChildItem is ls. "
                 "Push-Location and Pop-Location give you a location stack bash lacks.",
    },
    {
        "id": 3, "title": "Files & Folders",
        "sub": "New-, Copy-, Move-, Remove-. One verb pattern for everything.",
        "intro": "This is where Verb-Noun pays off. One noun — Item — covers files and "
                 "folders alike, and the verb decides what happens to it.",
        "cards": [
            card("New-Item -ItemType File", "New-Item — file",
                 "Creates a new empty file.",
                 syn="New-Item -ItemType File <name>",
                 demo="New-Item -ItemType File notes.txt",
                 tip="-ItemType is what distinguishes a file from a folder."),
            card("New-Item -ItemType Directory", "New-Item — directory",
                 "Creates a new folder.",
                 syn="New-Item -ItemType Directory <name>",
                 demo="New-Item -ItemType Directory Projects"),
            card("mkdir", "mkdir", "A shortcut function that creates a folder.",
                 syn="mkdir <name>", demo="mkdir Projects",
                 tip="Far less typing than New-Item -ItemType Directory, and it is a "
                     "real PowerShell function, not just an alias."),
            card("Copy-Item", "Copy-Item", "Copies a file.",
                 syn="Copy-Item <source> <destination>",
                 demo="Copy-Item file.txt backup.txt", tip="Alias: cp, copy."),
            card("Copy-Item -Recurse", "Copy-Item — recursive",
                 "Copies a folder and everything inside it.",
                 syn="Copy-Item <src> <dst> -Recurse",
                 demo="Copy-Item src\\ dst\\ -Recurse"),
            card("Move-Item", "Move-Item", "Moves a file or folder.",
                 syn="Move-Item <source> <destination>",
                 demo="Move-Item old.txt new.txt", tip="Alias: mv, move."),
            card("Rename-Item", "Rename-Item",
                 "Renames an item without moving it.",
                 syn="Rename-Item <old> <new>", demo="Rename-Item old.txt new.txt",
                 tip="PowerShell separates rename from move — unlike Linux, where mv "
                     "does both."),
            card("Remove-Item", "Remove-Item", "Deletes a file permanently.",
                 syn="Remove-Item <file>", demo="Remove-Item file.txt",
                 warn="Does not go to the Recycle Bin. It is gone."),
            card("Remove-Item -Recurse", "Remove-Item — recursive",
                 "Deletes a folder and all of its contents.",
                 syn="Remove-Item <folder> -Recurse",
                 demo="Remove-Item folder\\ -Recurse",
                 warn="The PowerShell equivalent of rm -r. Read the path twice."),
            card("Remove-Item -Force", "Remove-Item — force",
                 "Deletes read-only or otherwise protected items.",
                 syn="Remove-Item <file> -Force", demo="Remove-Item file.txt -Force",
                 tip="-Force also suppresses the confirmation prompt, which is exactly "
                     "why you should be certain before using it."),
            card("Test-Path", "Test-Path",
                 "Returns True or False depending on whether a path exists.",
                 syn="Test-Path <path>", demo="Test-Path C:\\Users\\" + PSUSER + "\\file.txt",
                 o="True",
                 tip="The standard guard in scripts: check before you act, so you don't "
                     "overwrite or fail on something missing."),
            card("Get-Item", "Get-Item",
                 "Returns the object for one specific file or folder.",
                 syn="Get-Item <path>", demo="Get-Item notes.txt",
                 tip="Get-Item is one thing; Get-ChildItem is what's inside it."),
        ],
        "recap": "One noun (Item), many verbs: New-, Copy-, Move-, Rename-, Remove-. "
                 "-Recurse means 'and everything inside', -Force overrides protection, "
                 "Test-Path checks before you leap.",
    },
    {
        "id": 4, "title": "Reading & Writing Files",
        "sub": "Get-, Set-, Add-, Out-.",
        "intro": "The same verb pattern applies to file contents. Get- reads, Set- "
                 "overwrites, Add- appends, Out- redirects.",
        "cards": [
            card("Get-Content", "Get-Content", "Prints the whole file.",
                 syn="Get-Content <file>", demo="Get-Content notes.txt",
                 o="I am learning PowerShell!", tip="Aliases: cat, type, gc."),
            card("Get-Content -Head", "Get-Content — head",
                 "Shows only the first N lines.",
                 syn="Get-Content <file> -Head <n>",
                 demo="Get-Content file.txt -Head 10"),
            card("Get-Content -Tail", "Get-Content — tail",
                 "Shows only the last N lines.",
                 syn="Get-Content <file> -Tail <n>",
                 demo="Get-Content file.txt -Tail 10"),
            card("Get-Content -Wait", "Get-Content — wait",
                 "Follows a file live as new lines are written.",
                 syn="Get-Content <file> -Wait", demo="Get-Content app.log -Wait",
                 tip="The PowerShell equivalent of tail -f. Invaluable when watching a "
                     "log while reproducing a fault. Ctrl+C to stop."),
            card("Set-Content", "Set-Content",
                 "Writes text to a file, replacing what was there.",
                 syn='Set-Content <file> "<text>"',
                 demo='Set-Content notes.txt "Hello"',
                 warn="Overwrites without asking."),
            card("Add-Content", "Add-Content",
                 "Appends text to a file, keeping what's already there.",
                 syn='Add-Content <file> "<text>"',
                 demo='Add-Content notes.txt "More text"',
                 tip="Set- replaces, Add- appends — the same relationship as > and >>."),
            card("Out-File", "Out-File",
                 "Redirects the output of a command into a file.",
                 syn="<command> | Out-File <file>",
                 demo="Get-Process | Out-File procs.txt"),
            card(">", "Redirect (overwrite)",
                 "Shorthand for sending output to a file, replacing it.",
                 syn="<command> > <file>", demo="Get-Date > date.txt"),
            card(">>", "Redirect (append)",
                 "Shorthand for appending output to a file.",
                 syn="<command> >> <file>", demo="Get-Date >> log.txt"),
            card("notepad", "notepad", "Opens a file in Notepad.",
                 syn="notepad <file>", demo="notepad notes.txt",
                 tip="PowerShell has no built-in terminal editor like nano — you hand "
                     "off to a Windows app."),
            card("Invoke-Item", "Invoke-Item",
                 "Opens a file with whatever application Windows associates with it.",
                 syn="Invoke-Item <file>", demo="Invoke-Item report.docx",
                 tip="Equivalent to double-clicking it in Explorer. Alias: ii."),
        ],
        "recap": "Get-Content reads (-Head, -Tail, -Wait), Set-Content overwrites, "
                 "Add-Content appends, Out-File and > / >> redirect.",
    },
    {
        "id": 5, "title": "System Information",
        "sub": "Interrogate the machine itself.",
        "intro": "Windows exposes its state through cmdlets and environment variables. "
                 "$env: is a drive you can read like any other.",
        "cards": [
            card("$env:USERNAME", "$env:USERNAME", "Your current Windows username.",
                 syn="$env:USERNAME", demo="$env:USERNAME", o=PSUSER,
                 tip="$env: is a PowerShell drive holding every environment variable."),
            card("$env:COMPUTERNAME", "$env:COMPUTERNAME", "The computer's name.",
                 syn="$env:COMPUTERNAME", demo="$env:COMPUTERNAME", o="WORKSTATION"),
            card("Get-ComputerInfo", "Get-ComputerInfo",
                 "A comprehensive system report — OS, BIOS, hardware, memory.",
                 syn="Get-ComputerInfo", demo="Get-ComputerInfo",
                 tip="Slow and very verbose. Pipe it to Select-Object to pick out just "
                     "the properties you actually want."),
            card("Get-Date", "Get-Date", "The current date and time as an object.",
                 syn="Get-Date", demo="Get-Date", o="Thursday, 13 August 2026 13:06:12",
                 tip="Because it returns an object, you can do arithmetic with it: "
                     "(Get-Date).AddDays(-7)."),
            card("Get-PSDrive", "Get-PSDrive",
                 "Shows all drives with used and free space.",
                 syn="Get-PSDrive", demo="Get-PSDrive",
                 o="Name  Used (GB)  Free (GB)  Root\n"
                   "C         91.0      339.0    C:\\",
                 tip="'Drives' in PowerShell include more than disks — Env:, Function: "
                     "and HKLM: (the registry) are drives too."),
            card("Get-Volume", "Get-Volume", "Shows disk volume information.",
                 syn="Get-Volume", demo="Get-Volume"),
            card("Get-PhysicalDisk", "Get-PhysicalDisk",
                 "Shows the physical disks themselves.",
                 syn="Get-PhysicalDisk", demo="Get-PhysicalDisk"),
            card("systeminfo", "systeminfo",
                 "The legacy CMD command — still works and still useful.",
                 syn="systeminfo", demo="systeminfo",
                 tip="Returns plain text, not objects, so you cannot pipe it into "
                     "Where-Object usefully. That is the general trade-off with legacy "
                     "commands."),
            card("$PSVersionTable", "$PSVersionTable",
                 "PowerShell's own version and edition.",
                 syn="$PSVersionTable", demo="$PSVersionTable"),
            card("Get-Host", "Get-Host",
                 "Information about the host program running PowerShell.",
                 syn="Get-Host", demo="Get-Host"),
        ],
        "recap": "$env: holds environment variables, Get-ComputerInfo and systeminfo "
                 "give the full picture, Get-PSDrive/Get-Volume cover storage.",
    },
    {
        "id": 6, "title": "Users & Permissions",
        "sub": "Windows guards with ACLs, not rwx.",
        "intro": "Windows does not use Linux's rwx bits. It uses Access Control Lists — "
                 "a list of entries saying which user or group may do what. Richer, and "
                 "considerably more verbose.",
        "cards": [
            card("whoami", "whoami",
                 "Shows your username including the domain or machine prefix.",
                 syn="whoami", demo="whoami", o="workstation\\" + PSUSER.lower()),
            card("whoami /groups", "whoami /groups",
                 "Lists every group your account belongs to.",
                 syn="whoami /groups", demo="whoami /groups",
                 tip="Group membership is how Windows grants most privileges — this is "
                     "the fastest way to see whether you're really an Administrator."),
            card("Get-LocalUser", "Get-LocalUser", "Lists local user accounts.",
                 syn="Get-LocalUser", demo="Get-LocalUser",
                 o="Name           Enabled  Description\n"
                   "Administrator  False    Built-in account\n"
                   + PSUSER + "         True"),
            card("Get-LocalGroup", "Get-LocalGroup", "Lists local groups.",
                 syn="Get-LocalGroup", demo="Get-LocalGroup"),
            card("New-LocalUser", "New-LocalUser", "Creates a new local user account.",
                 syn='New-LocalUser -Name "<name>"', demo='New-LocalUser -Name "Bob"',
                 tip="Requires an elevated (Administrator) session."),
            card("Add-LocalGroupMember", "Add-LocalGroupMember",
                 "Adds a user to a group.",
                 syn='Add-LocalGroupMember -Group "<group>" -Member "<user>"',
                 demo='Add-LocalGroupMember -Group "Administrators" -Member "Bob"',
                 warn="Adding someone to Administrators grants full control of the "
                      "machine. Be deliberate."),
            card("Get-Acl", "Get-Acl",
                 "Shows the access control list on a file or folder.",
                 syn="Get-Acl <path>", demo="Get-Acl C:\\Users\\" + PSUSER + "\\file.txt",
                 o="Path     Owner                 Access\n"
                   "file.txt WORKSTATION\\" + PSUSER + "  BUILTIN\\Administrators Allow FullControl",
                 tip="The Windows equivalent of reading ls -la's permission column — "
                     "but a list of entries rather than nine characters."),
            card("Set-Acl", "Set-Acl", "Applies a modified ACL back onto an item.",
                 syn="Set-Acl <path> <acl>", demo="Set-Acl file.txt $acl",
                 tip="The usual pattern is Get-Acl into a variable, modify it, then "
                     "Set-Acl it back."),
            card("icacls", "icacls",
                 "The legacy command-line tool for viewing and changing permissions.",
                 syn="icacls <path>", demo="icacls C:\\MyFolder",
                 tip="Older, but still the quickest way to grant a permission in one "
                     "line, and very common in real documentation."),
            card("Start-Process -Verb RunAs", "Run as Administrator",
                 "Launches a program elevated, triggering a UAC prompt.",
                 syn="Start-Process <program> -Verb RunAs",
                 demo="Start-Process powershell -Verb RunAs",
                 tip="The closest Windows equivalent to sudo — but it elevates a whole "
                     "new process, rather than one command."),
        ],
        "recap": "whoami tells you who you are, Get-LocalUser/Group manage accounts, "
                 "Get-Acl/Set-Acl and icacls handle permissions, and -Verb RunAs "
                 "elevates.",
    },
    {
        "id": 7, "title": "Processes & Services",
        "sub": "See them, start them, end them.",
        "intro": "Processes are running programs; services are background programs "
                 "Windows manages for you. Both follow the same verb pattern.",
        "cards": [
            card("Get-Process", "Get-Process", "Lists all running processes.",
                 syn="Get-Process", demo="Get-Process",
                 o="Handles  CPU(s)     Id  ProcessName\n    412   12.53   4821  chrome",
                 tip="Aliases: ps, gps."),
            card("Get-Process -Name", "Get-Process — by name",
                 "Finds a specific process by name.",
                 syn="Get-Process -Name <name>", demo="Get-Process -Name chrome",
                 tip="No .exe on the end — the process name, not the filename."),
            card("Stop-Process -Name", "Stop-Process — by name",
                 "Stops a process by name.",
                 syn="Stop-Process -Name <name>", demo="Stop-Process -Name notepad",
                 tip="Equivalent to pkill. Alias: kill."),
            card("Stop-Process -Id", "Stop-Process — by ID",
                 "Stops one specific process by its numeric ID.",
                 syn="Stop-Process -Id <pid>", demo="Stop-Process -Id 1234",
                 tip="Safer than by name when several processes share a name."),
            card("Stop-Process -Force", "Stop-Process — force",
                 "Force-kills a process that will not stop politely.",
                 syn="Stop-Process -Name <name> -Force",
                 demo="Stop-Process -Name app -Force",
                 warn="No chance to save. The equivalent of kill -9."),
            card("Start-Process", "Start-Process", "Launches a program.",
                 syn="Start-Process <program>", demo="Start-Process notepad"),
            card("Start-Process -Wait", "Start-Process — wait",
                 "Launches a program and waits for it to finish before continuing.",
                 syn="Start-Process <program> -Wait", demo="Start-Process setup.exe -Wait",
                 tip="Essential in scripts — without -Wait the script races ahead while "
                     "the installer is still running."),
            card("Get-Service", "Get-Service", "Lists Windows services.",
                 syn="Get-Service", demo="Get-Service",
                 o="Status   Name       DisplayName\nRunning  Spooler    Print Spooler"),
            card("Start-Service", "Start-Service", "Starts a service.",
                 syn="Start-Service -Name <service>", demo="Start-Service -Name wuauserv"),
            card("Stop-Service", "Stop-Service", "Stops a service.",
                 syn="Stop-Service -Name <service>", demo="Stop-Service -Name Spooler"),
            card("Restart-Service", "Restart-Service",
                 "Stops and starts a service in one step.",
                 syn="Restart-Service -Name <service>",
                 demo="Restart-Service -Name Spooler",
                 tip="The standard first move when a Windows subsystem misbehaves — "
                     "restarting the Print Spooler fixes a surprising amount."),
        ],
        "recap": "Get-/Stop-/Start-Process handle programs; Get-/Start-/Stop-/"
                 "Restart-Service handle background services. -Force is the last resort.",
    },
    {
        "id": 8, "title": "Networking",
        "sub": "Reach across the wire and prove the path.",
        "intro": "PowerShell's networking cmdlets return objects, which means you can "
                 "test a condition rather than read text and guess.",
        "cards": [
            card("Get-NetIPAddress", "Get-NetIPAddress",
                 "Shows the IP addresses configured on this machine.",
                 syn="Get-NetIPAddress", demo="Get-NetIPAddress",
                 o="IPAddress    InterfaceAlias  AddressFamily\n"
                   "192.168.1.42 Wi-Fi           IPv4"),
            card("Get-NetAdapter", "Get-NetAdapter",
                 "Lists the network adapters and their status.",
                 syn="Get-NetAdapter", demo="Get-NetAdapter",
                 o="Name    InterfaceDescription    Status  MacAddress\n"
                   "Ethernet0  Intel(R) 82574L      Up      00-0C-29-6B-A6-42",
                 tip="MacAddress here is how you tell two identical-looking adapters "
                     "apart — exactly the technique used to fix a VM's NIC config."),
            card("Test-Connection", "Test-Connection",
                 "Pings a host to test reachability.",
                 syn="Test-Connection <host>", demo="Test-Connection google.com",
                 tip="Alias-ish equivalent of ping, but it returns objects."),
            card("Test-Connection -Count 4", "Test-Connection — count",
                 "Sends exactly N pings then stops.",
                 syn="Test-Connection <host> -Count <n>",
                 demo="Test-Connection google.com -Count 4"),
            card("Test-NetConnection", "Test-NetConnection",
                 "Tests whether a specific TCP port is reachable.",
                 syn="Test-NetConnection <host> -Port <port>",
                 demo="Test-NetConnection google.com -Port 443",
                 o="ComputerName     : google.com\nTcpTestSucceeded : True",
                 tip="Far more useful than ping for diagnosing a service. ICMP is often "
                     "blocked while the actual port works perfectly — TcpTestSucceeded "
                     "is the answer that matters."),
            card("Resolve-DnsName", "Resolve-DnsName", "Looks up DNS records.",
                 syn="Resolve-DnsName <domain>", demo="Resolve-DnsName google.com",
                 tip="Add -Type SRV to look up service records — how a domain-joined "
                     "client finds its domain controller."),
            card("Get-NetTCPConnection", "Get-NetTCPConnection",
                 "Shows open TCP connections and listening ports.",
                 syn="Get-NetTCPConnection", demo="Get-NetTCPConnection",
                 tip="The object-based replacement for netstat."),
            card("Invoke-WebRequest", "Invoke-WebRequest",
                 "Fetches a URL — the rough equivalent of curl or wget.",
                 syn="Invoke-WebRequest <url>", demo="Invoke-WebRequest https://example.com",
                 tip="Alias: iwr, curl, wget. Note those last two are ALIASES on "
                     "Windows, not the real curl/wget — the parameters differ."),
            card("Invoke-RestMethod", "Invoke-RestMethod",
                 "Calls a REST API and converts the JSON reply into objects.",
                 syn="Invoke-RestMethod <url>",
                 demo="Invoke-RestMethod https://api.example.com",
                 tip="Use this over Invoke-WebRequest for APIs — you get usable objects "
                     "instead of a raw string you'd have to parse."),
            card("ipconfig", "ipconfig", "The classic CMD network summary.",
                 syn="ipconfig /all", demo="ipconfig /all",
                 tip="Still the fastest way to see everything at once, which is why it "
                     "survives despite the newer cmdlets."),
            card("tracert", "tracert", "Traces the route to a host.",
                 syn="tracert <host>", demo="tracert google.com"),
            card("netstat", "netstat", "Shows connections and listening ports.",
                 syn="netstat -ano", demo="netstat -ano",
                 tip="-ano includes the owning process ID, so you can match a port back "
                     "to a program with Get-Process -Id."),
        ],
        "recap": "Test-NetConnection -Port is the diagnostic that actually matters; "
                 "Get-NetIPAddress/Adapter show your config, Resolve-DnsName checks DNS, "
                 "Invoke-WebRequest/RestMethod fetch from the web.",
    },
    {
        "id": 9, "title": "Package Management",
        "sub": "winget & Chocolatey — install the world from the terminal.",
        "intro": "Windows now has real package managers. winget ships with Windows; "
                 "Chocolatey is the older third-party option with a larger catalogue.",
        "cards": [
            card("winget search", "winget search", "Searches for an app by name.",
                 syn="winget search <term>", demo="winget search vlc",
                 o="Name  Id       Version\nVLC   VLC.VLC  3.0.20"),
            card("winget install", "winget install", "Installs an application.",
                 syn="winget install <id>", demo="winget install VLC.VLC",
                 tip="Use the Id column from the search, not the display name — Ids are "
                     "unique, names are not."),
            card("winget upgrade", "winget upgrade", "Updates one application.",
                 syn="winget upgrade <id>", demo="winget upgrade VLC.VLC"),
            card("winget upgrade --all", "winget upgrade — all",
                 "Updates every installed app winget knows about.",
                 syn="winget upgrade --all", demo="winget upgrade --all",
                 tip="The closest Windows gets to sudo apt upgrade."),
            card("winget uninstall", "winget uninstall", "Removes an application.",
                 syn="winget uninstall <id>", demo="winget uninstall VLC.VLC"),
            card("winget list", "winget list", "Lists installed applications.",
                 syn="winget list", demo="winget list"),
            card("winget show", "winget show", "Shows details about a package.",
                 syn="winget show <id>", demo="winget show VLC.VLC"),
            card("choco install", "choco install", "Installs a Chocolatey package.",
                 syn="choco install <package>", demo="choco install git",
                 tip="Chocolatey needs an elevated prompt for most operations."),
            card("choco upgrade all", "choco upgrade all",
                 "Updates every Chocolatey package.",
                 syn="choco upgrade all", demo="choco upgrade all"),
            card("choco search", "choco search", "Searches the Chocolatey catalogue.",
                 syn="choco search <term>", demo="choco search python"),
        ],
        "recap": "winget search → install → upgrade → uninstall covers the whole cycle, "
                 "with Chocolatey as the parallel system. Always install by Id.",
    },
    {
        "id": 10, "title": "Searching & Filtering",
        "sub": "The pipeline carries objects, not text.",
        "intro": "This is the single biggest difference from bash. In Linux a pipe "
                 "carries TEXT, so you cut and grep columns. In PowerShell a pipe "
                 "carries OBJECTS with named properties — so you filter on a property "
                 "by name, and never have to count columns again.",
        "cards": [
            card("Where-Object", "Where-Object",
                 "Filters pipeline objects by a condition.",
                 syn="<command> | Where-Object <property> <op> <value>",
                 demo="Get-Process | Where-Object CPU -gt 10",
                 tip="Alias: where, ?. Operators are -eq -ne -gt -lt -ge -le -like "
                     "-match — not > or ==, because > means redirect."),
            card("Select-Object", "Select-Object",
                 "Picks which properties to keep.",
                 syn="<command> | Select-Object <props>",
                 demo="Get-Process | Select-Object Name,CPU",
                 tip="Alias: select."),
            card("Select-Object -First", "Select-Object — first N",
                 "Takes only the first N results.",
                 syn="<command> | Select-Object -First <n>",
                 demo="Get-Process | Select-Object -First 5"),
            card("Sort-Object", "Sort-Object", "Sorts by a property.",
                 syn="<command> | Sort-Object <property> [-Descending]",
                 demo="Get-Process | Sort-Object CPU -Descending",
                 tip="Sorting by a real number property, not by text — so 10 correctly "
                     "sorts after 9, which text sorting gets wrong."),
            card("Select-String", "Select-String",
                 "Searches for text inside files — the grep of PowerShell.",
                 syn='Select-String "<pattern>" <file>',
                 demo='Select-String "error" C:\\logs\\app.log',
                 tip="Alias: sls."),
            card("Get-ChildItem -Filter", "Get-ChildItem — filter",
                 "Finds files by name pattern — the find of PowerShell.",
                 syn="Get-ChildItem <path> -Filter <pattern> -Recurse",
                 demo="Get-ChildItem ~ -Filter *.txt -Recurse",
                 tip="-Filter is faster than -Include because the filesystem does the "
                     "work rather than PowerShell."),
            card("Measure-Object", "Measure-Object",
                 "Counts, sums or averages — the wc of PowerShell.",
                 syn="<command> | Measure-Object [-Line|-Sum|-Average]",
                 demo="Get-Content file.txt | Measure-Object -Line",
                 o="Lines  Words  Characters\n   42"),
            card("Group-Object", "Group-Object",
                 "Groups results by the value of a property.",
                 syn="<command> | Group-Object <property>",
                 demo="Get-Process | Group-Object Company",
                 tip="Gives you counts per group in one step — no sort | uniq -c dance."),
            card("Format-Table", "Format-Table", "Formats output as a neat table.",
                 syn="<command> | Format-Table <props>",
                 demo="Get-Process | Format-Table Name,CPU,Id",
                 warn="Format-* must come LAST. It converts objects into formatting "
                      "instructions, so anything piped after it gets nonsense."),
            card("Format-List", "Format-List",
                 "Formats output as a detailed list, one property per line.",
                 syn="<command> | Format-List *",
                 demo="Get-Process -Name chrome | Format-List *",
                 tip="Format-List * is how you discover what properties an object "
                     "actually has."),
        ],
        "recap": "Where-Object filters, Select-Object picks properties, Sort-Object "
                 "orders, Measure-Object counts, Group-Object tallies. Format-* always "
                 "goes last.",
    },
    {
        "id": 11, "title": "Variables, Pipelines & Scripts",
        "sub": "Turn commands into programs.",
        "intro": "A variable starts with $. A script is a .ps1 file of the same commands "
                 "you type. This is where the shell becomes a language.",
        "cards": [
            card("$variable", "Variables",
                 "Stores a value or an object for later use.",
                 syn='$name = "<value>"', demo='$name = "Ada"',
                 tip="Variables hold whole objects, not just text: "
                     "$p = Get-Process then $p.Count works."),
            card("$env:USERNAME", "$env:USERNAME", "Your current username.",
                 syn="$env:USERNAME", demo="$env:USERNAME", o=PSUSER),
            card("$env:COMPUTERNAME", "$env:COMPUTERNAME", "The machine name.",
                 syn="$env:COMPUTERNAME", demo="$env:COMPUTERNAME"),
            card("$env:USERPROFILE", "$env:USERPROFILE",
                 "The full path to your home folder.",
                 syn="$env:USERPROFILE", demo="$env:USERPROFILE",
                 o="C:\\Users\\" + PSUSER),
            card("$env:PATH", "$env:PATH",
                 "The list of folders searched for commands.",
                 syn="$env:PATH", demo="$env:PATH",
                 tip="When Windows says a command isn't recognised, this is what to "
                     "check first."),
            card("$env:TEMP", "$env:TEMP", "The temporary files directory.",
                 syn="$env:TEMP", demo="$env:TEMP"),
            card("$PSHome", "$PSHome", "Where PowerShell itself is installed.",
                 syn="$PSHome", demo="$PSHome"),
            card("|", "The pipeline",
                 "Passes objects from one cmdlet to the next.",
                 syn="<command> | <command>",
                 demo="Get-Process | Sort-Object CPU -Descending | Select-Object -First 5",
                 tip="Read it left to right as a sentence: get the processes, sort them "
                     "by CPU, take the top five."),
            card(".ps1", "Script files",
                 "A plain text file of PowerShell commands, run as a program.",
                 syn=".\\<script>.ps1", demo=".\\myscript.ps1",
                 tip="You must write .\\ before the name. PowerShell deliberately does "
                     "not run scripts from the current directory otherwise — a "
                     "protection against a malicious file shadowing a real command."),
            card("Set-ExecutionPolicy", "Execution policy",
                 "Controls whether scripts are allowed to run at all.",
                 syn="Set-ExecutionPolicy RemoteSigned -Scope CurrentUser",
                 demo="Set-ExecutionPolicy RemoteSigned -Scope CurrentUser",
                 tip="The default blocks scripts, which is why your first .ps1 refuses "
                     "to run. RemoteSigned allows local scripts but requires downloaded "
                     "ones to be signed."),
            card("Read-Host", "Read-Host", "Prompts the user for input.",
                 syn='$x = Read-Host "<prompt>"', demo='$name = Read-Host "Your name"'),
        ],
        "recap": "$ makes a variable, $env: reads the environment, | chains cmdlets, "
                 "and a .ps1 run with .\\ turns it all into a reusable program.",
    },
    {
        "id": 12, "title": "Getting Help",
        "sub": "Never memorise what you can look up.",
        "intro": "PowerShell's help system is the best of any shell — it is discoverable "
                 "by design. If you know the verb or the noun, you can find the cmdlet.",
        "cards": [
            card("Get-Help", "Get-Help", "Shows help for any cmdlet.",
                 syn="Get-Help <cmdlet>", demo="Get-Help Get-Process",
                 tip="Aliases: help, man."),
            card("Get-Help -Detailed", "Get-Help — detailed",
                 "Shows full parameter descriptions.",
                 syn="Get-Help <cmdlet> -Detailed",
                 demo="Get-Help Get-Process -Detailed"),
            card("Get-Help -Examples", "Get-Help — examples",
                 "Shows only worked examples.",
                 syn="Get-Help <cmdlet> -Examples",
                 demo="Get-Help Get-Process -Examples",
                 tip="Usually the most useful switch — real usage beats parameter "
                     "descriptions when you're stuck."),
            card("Get-Help -Online", "Get-Help — online",
                 "Opens the official Microsoft documentation in your browser.",
                 syn="Get-Help <cmdlet> -Online", demo="Get-Help Get-Process -Online"),
            card("Update-Help", "Update-Help",
                 "Downloads the latest help files from Microsoft.",
                 syn="Update-Help", demo="Update-Help",
                 tip="Help ships incomplete on a fresh Windows install — run this once "
                     "and the examples appear."),
            card("Get-Command", "Get-Command",
                 "Finds cmdlets matching a pattern.",
                 syn="Get-Command <pattern>", demo="Get-Command *process*",
                 tip="The answer to 'there must be a cmdlet for this'."),
            card("Get-Command -Verb", "Get-Command — by verb",
                 "Lists every cmdlet using a given verb.",
                 syn="Get-Command -Verb <verb>", demo="Get-Command -Verb Get"),
            card("Get-Command -Noun", "Get-Command — by noun",
                 "Lists every cmdlet acting on a given noun.",
                 syn="Get-Command -Noun <noun>", demo="Get-Command -Noun *File*",
                 tip="Searching by noun is the fastest route when you know WHAT you "
                     "want to act on but not the verb."),
            card("Get-Alias", "Get-Alias", "Shows what a short alias maps to.",
                 syn="Get-Alias <alias>", demo="Get-Alias ls"),
            card("Get-Member", "Get-Member",
                 "Lists every property and method an object has.",
                 syn="<command> | Get-Member", demo="Get-Process | Get-Member",
                 tip="The most important discovery cmdlet in PowerShell. It tells you "
                     "what you can filter and sort on — pipe anything into it when you "
                     "don't know what you're holding."),
        ],
        "recap": "Get-Help explains, -Examples shows usage, Get-Command finds cmdlets by "
                 "verb or noun, and Get-Member reveals what an object can actually do.",
    },
    {
        "id": 13, "title": "Putting It Together",
        "sub": "How the Final Trials are built.",
        "intro": "The Final Trials chain these cmdlets into complete tasks, exactly like "
                 "the guided exercises at the end of the lab. Nothing new is introduced "
                 "— you now decide WHICH cmdlet, and in what order.",
        "cards": [
            card("Trial 1", "Explore your system",
                 "Identify the machine: user, hostname, OS, version, drives.",
                 syn="$env:USERNAME · $env:COMPUTERNAME · Get-ComputerInfo · "
                     "$PSVersionTable · Get-PSDrive",
                 tip="The first thing to run on any unfamiliar Windows box."),
            card("Trial 2", "Build a folder structure",
                 "Create a nested project tree, add files, copy and rename them.",
                 syn="New-Item -ItemType Directory · New-Item -ItemType File · "
                     "Copy-Item · Rename-Item · Test-Path",
                 tip="Test-Path afterwards to prove each step worked."),
            card("Trial 3", "Find and search",
                 "Locate files by pattern, then search inside them.",
                 syn="Get-ChildItem -Filter -Recurse · Select-String · Measure-Object",
                 tip="Get-ChildItem for names, Select-String for contents."),
            card("Trial 4", "Monitor the machine",
                 "Inspect processes and services, sort by usage, stop something.",
                 syn="Get-Process | Sort-Object CPU -Desc | Select-Object -First 5 · "
                     "Get-Service · Stop-Process",
                 tip="Build the pipeline one stage at a time — run it, look, then add "
                     "the next |."),
            card("Trial 5", "Write a script",
                 "Store values in variables and save the commands as a .ps1.",
                 syn="$var = ... · Read-Host · Set-Content script.ps1 · .\\script.ps1",
                 tip="If it refuses to run, it is the execution policy, not your code."),
        ],
        "recap": "Every trial is a chain of things you already know. Decide the goal, "
                 "pick the cmdlet for each stage, and check the result before adding the "
                 "next pipe.",
    },
    {
        # Standalone: extends beyond the original lab, so it has no matching zone.
        "id": 14, "title": "Active Directory", "standalone": True,
        "sub": "Domains, users, groups and joining machines.",
        "intro": "Active Directory is Microsoft's directory service: one central place "
                 "holding every user, group and computer in a domain. These cmdlets "
                 "come from the ActiveDirectory module — present on a Domain Controller, "
                 "and available on a workstation by installing RSAT. Everything here is "
                 "ordinary administration: reading the directory and managing accounts "
                 "you are responsible for.",
        "cards": [
            card("Import-Module ActiveDirectory", "Loading the module",
                 "Makes the AD cmdlets available in your session.",
                 syn="Import-Module ActiveDirectory", demo="Import-Module ActiveDirectory",
                 tip="On a Domain Controller it loads automatically. On a client you "
                     "need RSAT first: "
                     "Add-WindowsCapability -Online -Name Rsat.ActiveDirectory*"),
            card("Get-ADDomain", "Get-ADDomain",
                 "Shows the domain's name, mode and structure.",
                 syn="Get-ADDomain", demo="Get-ADDomain",
                 o="DNSRoot           : corp.local\n"
                   "NetBIOSName       : CORP\n"
                   "DomainMode        : Windows2016Domain\n"
                   "DistinguishedName : DC=corp,DC=local",
                 tip="DistinguishedName (DN) is how AD addresses everything: "
                     "DC=corp,DC=local is the domain root, and every object hangs "
                     "below it."),
            card("Get-ADForest", "Get-ADForest",
                 "Shows the forest — the outermost boundary, which can hold several "
                 "domains.",
                 syn="Get-ADForest", demo="Get-ADForest",
                 tip="A small lab has one forest with one domain, so forest and domain "
                     "look almost identical. The distinction matters once there are "
                     "several domains."),
            card("Get-ADDomainController", "Get-ADDomainController",
                 "Lists the domain controllers serving the domain.",
                 syn="Get-ADDomainController", demo="Get-ADDomainController",
                 o="Name       : SRV1\nDomain     : corp.local\nIPv4Address: 192.168.1.10"),
            card("Get-ADUser", "Get-ADUser", "Retrieves user accounts from the directory.",
                 syn="Get-ADUser -Identity <user>", demo="Get-ADUser -Identity jsmith",
                 o="Name              : John Smith\nSamAccountName    : jsmith\nEnabled : True",
                 tip="Add -Properties * to see every attribute, or "
                     '-Filter * to list all users. Get-ADUser -Filter * is the '
                     "directory-wide listing."),
            card("New-ADUser", "New-ADUser", "Creates a new user account.",
                 syn="New-ADUser -Name <name> -SamAccountName <login> "
                     "-AccountPassword (Read-Host -AsSecureString) -Enabled $true",
                 demo='New-ADUser -Name "John Smith" -SamAccountName jsmith '
                      '-AccountPassword (Read-Host -AsSecureString) -Enabled $true',
                 tip="Always supply the password with (Read-Host -AsSecureString) so it "
                     "is typed at the prompt, never written in the script."),
            card("Set-ADUser", "Set-ADUser", "Modifies an existing account's attributes.",
                 syn="Set-ADUser -Identity <user> -<Property> <value>",
                 demo='Set-ADUser -Identity jsmith -Department "IT"'),
            card("Enable-ADAccount", "Enable-/Disable-ADAccount",
                 "Enables or disables an account without deleting it.",
                 syn="Disable-ADAccount -Identity <user>",
                 demo="Disable-ADAccount -Identity jsmith",
                 tip="Disabling is the correct first step when someone leaves — it "
                     "preserves the account and its permissions history, unlike deleting."),
            card("Unlock-ADAccount", "Unlock-ADAccount",
                 "Unlocks an account locked out by too many bad password attempts.",
                 syn="Unlock-ADAccount -Identity <user>",
                 demo="Unlock-ADAccount -Identity jsmith",
                 tip="Probably the single most common help-desk task in any AD "
                     "environment."),
            card("Set-ADAccountPassword", "Set-ADAccountPassword",
                 "Resets a user's password.",
                 syn="Set-ADAccountPassword -Identity <user> -Reset "
                     "-NewPassword (Read-Host -AsSecureString)",
                 demo="Set-ADAccountPassword -Identity jsmith -Reset "
                      "-NewPassword (Read-Host -AsSecureString)",
                 warn="Never hard-code a password in a script. Prompt for it with "
                      "-AsSecureString, and pair a reset with "
                      "-ChangePasswordAtLogon $true so the user sets their own."),
            card("Search-ADAccount", "Search-ADAccount",
                 "Finds accounts by state — locked out, disabled, expired or inactive.",
                 syn="Search-ADAccount -<State>",
                 demo="Search-ADAccount -LockedOut",
                 tip="Search-ADAccount -AccountDisabled and -AccountInactive are "
                     "routine hygiene checks worth running periodically."),
            card("Get-ADGroup", "Get-ADGroup", "Retrieves groups from the directory.",
                 syn="Get-ADGroup -Identity <group>",
                 demo='Get-ADGroup -Identity "Domain Admins"'),
            card("New-ADGroup", "New-ADGroup", "Creates a new group.",
                 syn="New-ADGroup -Name <name> -GroupScope <scope> "
                     "-GroupCategory Security",
                 demo='New-ADGroup -Name "IT Staff" -GroupScope Global '
                      '-GroupCategory Security',
                 tip="Security groups grant permissions; Distribution groups are only "
                     "for email. Pick Security unless you specifically mean the latter."),
            card("Add-ADGroupMember", "Add-ADGroupMember", "Adds a user to a group.",
                 syn="Add-ADGroupMember -Identity <group> -Members <user>",
                 demo='Add-ADGroupMember -Identity "IT Staff" -Members jsmith',
                 warn="Membership of Domain Admins grants total control of the domain. "
                      "Grant the least privilege that does the job, and keep that group "
                      "as small as you can."),
            card("Get-ADGroupMember", "Get-ADGroupMember",
                 "Lists who is in a group.",
                 syn="Get-ADGroupMember -Identity <group>",
                 demo='Get-ADGroupMember -Identity "Domain Admins"',
                 tip="Auditing the membership of privileged groups is a basic, "
                     "high-value security check."),
            card("Get-ADComputer", "Get-ADComputer",
                 "Retrieves computer accounts — every joined machine has one.",
                 syn="Get-ADComputer -Identity <name>",
                 demo="Get-ADComputer -Filter * -Properties OperatingSystem",
                 tip="Joining a machine to a domain creates a computer OBJECT with its "
                     "own account and password, which is why a broken trust "
                     "relationship is a real thing."),
            card("New-ADOrganizationalUnit", "New-ADOrganizationalUnit",
                 "Creates an OU — a container used to organise objects and target "
                 "Group Policy.",
                 syn='New-ADOrganizationalUnit -Name <name> -Path <DN>',
                 demo='New-ADOrganizationalUnit -Name "Clients" -Path "DC=corp,DC=local"',
                 tip="OUs are not groups. Groups grant permissions; OUs organise objects "
                     "and are what Group Policy is applied to."),
            card("Install-WindowsFeature AD-Domain-Services",
                 "Installing the AD DS role",
                 "Adds the Active Directory Domain Services role to a server.",
                 syn="Install-WindowsFeature -Name AD-Domain-Services "
                     "-IncludeManagementTools",
                 demo="Install-WindowsFeature -Name AD-Domain-Services "
                      "-IncludeManagementTools",
                 tip="This installs the role but does NOT create a domain — that is the "
                     "next step, and forgetting it is a classic first-time mistake."),
            card("Install-ADDSForest", "Install-ADDSForest",
                 "Promotes the server to a Domain Controller, creating a new forest "
                 "and domain.",
                 syn="Install-ADDSForest -DomainName <fqdn> -InstallDns",
                 demo="Install-ADDSForest -DomainName corp.local -InstallDns",
                 warn="Reboots the server and asks for a DSRM recovery password. Do this "
                      "on a lab VM, not a machine anyone is relying on."),
            card("Add-Computer", "Add-Computer",
                 "Joins this machine to a domain.",
                 syn="Add-Computer -DomainName <domain> -Credential (Get-Credential) "
                     "-Restart",
                 demo="Add-Computer -DomainName corp.local "
                      "-Credential (Get-Credential) -Restart",
                 tip="Get-Credential prompts securely rather than taking a password on "
                     "the command line — where it would land in your shell history. "
                     "The client's DNS must point at the DC or this fails."),
            card("Test-ComputerSecureChannel", "Test-ComputerSecureChannel",
                 "Verifies the trust relationship between this machine and the domain.",
                 syn="Test-ComputerSecureChannel -Verbose",
                 demo="Test-ComputerSecureChannel -Verbose", o="True",
                 tip="False here is the cause of 'The trust relationship between this "
                     "workstation and the primary domain failed'. Repair it with "
                     "-Repair and domain credentials."),
            card("nltest /dsgetdc", "nltest",
                 "Asks which domain controller this machine is actually using.",
                 syn="nltest /dsgetdc:<domain>", demo="nltest /dsgetdc:corp.local",
                 tip="A fast way to confirm a client can both find and reach a DC — "
                     "which is really a DNS test in disguise."),
            card("Resolve-DnsName -Type SRV", "Finding the DC via DNS",
                 "Looks up the SRV records clients use to locate a domain controller.",
                 syn="Resolve-DnsName -Name _ldap._tcp.dc._msdcs.<domain> -Type SRV",
                 demo="Resolve-DnsName -Name _ldap._tcp.dc._msdcs.corp.local -Type SRV",
                 tip="If this fails, a domain join will fail too — no matter how well "
                     "ping works. AD depends on DNS more than on anything else."),
            card("dcdiag", "dcdiag",
                 "Runs a battery of health checks against a domain controller.",
                 syn="dcdiag /test:<test>", demo="dcdiag /test:dns",
                 tip="Run on the DC itself. dcdiag /test:dns is the first thing to try "
                     "when clients cannot find the domain."),
        ],
        "recap": "Get-AD* reads the directory, New-/Set-/Add-AD* manages it. Prompt for "
                 "credentials with Get-Credential and passwords with "
                 "(Read-Host -AsSecureString) — never in plain text. Almost every domain "
                 "join failure is really a DNS failure.",
    },
]


def _cmd_matches(expected, typed):
    """Forgiving compare for follow-along (PowerShell is case-INsensitive)."""
    return " ".join(typed.split()).lower() == " ".join(expected.split()).lower()


def _para(text, first="  ", rest="  "):
    """Wrap a paragraph with a hanging indent (wrap() indents every line the same)."""
    return textwrap.fill(text, width=76, initial_indent=first,
                         subsequent_indent=rest)


def teach_card(cd, idx, total):
    """Show one teaching card, then invite the learner to type it once."""
    print()
    print(C.GREY + f"  [{idx}/{total}]" + C.RESET + "  "
          + C.CYAN + C.BOLD + cd["c"] + C.RESET
          + C.GREY + "  —  " + C.RESET + C.WHITE + cd["n"] + C.RESET)
    print(C.GREY + "  " + "─" * 58 + C.RESET)
    print(C.WHITE + _para(cd["w"]) + C.RESET)

    if cd.get("syn"):
        print()
        print(C.GREY + "    syntax   " + C.RESET + C.YELLOW + cd["syn"] + C.RESET)
    if cd.get("demo"):
        print(C.GREY + "    example  " + C.RESET + C.GREEN + "PS> " + cd["demo"] + C.RESET)
    if cd.get("o"):
        print(C.GREY + "  ┌─ output " + "─" * 47 + C.RESET)
        for ln in cd["o"].split("\n"):
            print(C.GREY + "  │ " + C.RESET + C.WHITE + ln + C.RESET)
        print(C.GREY + "  └" + "─" * 57 + C.RESET)
    if cd.get("tip"):
        print(C.YELLOW + _para("💡 " + cd["tip"], "  ", "     ") + C.RESET)
    if cd.get("warn"):
        print(C.RED + _para("⚠  " + cd["warn"], "  ", "     ") + C.RESET)

    if not cd.get("demo"):
        return ask(C.GREY + "\n  press Enter for the next cmdlet…" + C.RESET)

    print(C.DIM + "\n  Type it yourself to lock it in "
          + C.RESET + C.GREY + "(Enter to skip · 'next' to move on · 'quit' to leave)"
          + C.RESET)
    while True:
        raw = ask(C.CYAN + "  PS " + C.MAGENTA + "class> " + C.RESET)
        low = raw.strip().lower()
        if low == "quit":
            return "quit"
        if low in ("", "next", "skip", "n"):
            return None
        if _cmd_matches(cd["demo"], raw.strip()):
            print(C.GREEN + "  ✓ exactly right." + C.RESET)
            return None
        print(C.RED + "  ✗ not quite — it was:  " + C.BOLD + cd["demo"] + C.RESET
              + C.GREY + "  (Enter to move on, or try again)" + C.RESET)


def play_lesson(lesson, p):
    """Walk one classroom lesson. Returns 'quit' or 'done'."""
    clear()
    banner()
    print(C.BLUE + C.BOLD + f"  ⟪ Class {lesson['id']} · {lesson['title']} ⟫" + C.RESET)
    print(C.GREY + _para(lesson["sub"]) + C.RESET)
    print(C.GREY + "  " + "─" * 58 + C.RESET)
    print(C.WHITE + _para(lesson["intro"]) + C.RESET)
    if ask(C.GREY + "\n  press Enter to begin the lesson…" + C.RESET) == "quit":
        return "quit"

    cards = lesson["cards"]
    for i, cd in enumerate(cards, 1):
        if teach_card(cd, i, len(cards)) == "quit":
            print(C.YELLOW + "\n  Lesson bookmarked. Come back anytime. ⚡" + C.RESET)
            save_progress(p)
            return "quit"

    lessons = p.setdefault("lessons", {})
    rec = lessons.get(str(lesson["id"]), {})
    rec["studied"] = True
    rec["times"] = rec.get("times", 0) + 1
    lessons[str(lesson["id"])] = rec
    save_progress(p)

    print("\n" + C.GREEN + C.BOLD + "  ═══ Class complete ═══" + C.RESET)
    print(C.WHITE + _para(lesson["recap"]) + C.RESET)

    target = next((l for l in ALL_LEVELS if l["id"] == lesson["id"]), None)
    if target:
        print(C.CYAN + _para("You're ready for Zone %d: %s."
                             % (target["id"], target["title"])) + C.RESET)
        go = ask(C.CYAN + "\n  Take the challenge now? (y/N) " + C.RESET).strip().lower()
        if go == "quit":
            return "quit"
        if go == "y":
            play_level(target, p)
    else:
        ask(C.GREY + "\n  press Enter to continue…" + C.RESET)
    return "done"


def classroom(p):
    """Lesson picker. Every class is open from the start — teaching isn't gated."""
    while True:
        clear()
        banner()
        print(C.BOLD + "  📖 Classroom  " + C.RESET
              + C.GREY + "(learn the cmdlets first, then take the challenge)\n"
              + C.RESET)
        lessons = p.get("lessons", {})
        for ls in LESSONS:
            rec = lessons.get(str(ls["id"]), {})
            mark = (C.GREEN + "✔ studied" + C.RESET) if rec.get("studied") \
                else (C.GREY + "· new ·" + C.RESET)
            num = C.CYAN + f"{ls['id']:>2}" + C.RESET
            name = C.WHITE + ls["title"] + C.RESET
            cnt = C.GREY + f"{len(ls['cards']):>2} cmdlets" + C.RESET
            print(f"   {num}  {name:<32} {cnt}   {mark}")
        print(C.GREY + "\n   b) back" + C.RESET)
        choice = ask(C.CYAN + "\n  choose a class number: " + C.RESET).strip().lower()
        if choice in ("b", "back", "quit", ""):
            return
        if not choice.isdigit():
            continue
        target = next((l for l in LESSONS if l["id"] == int(choice)), None)
        if target and play_lesson(target, p) == "quit":
            return


def level_select(p):
    while True:
        clear()
        banner()
        done = completed_count(p)
        print(C.GREY + f"  Rank: " + C.RESET + C.MAGENTA + C.BOLD
              + rank_for(done) + C.RESET
              + C.GREY + f"    Total XP: " + C.RESET + C.BOLD
              + str(p.get("total_xp", 0)) + C.RESET)
        print(C.GREY + "  " + "─" * 58 + C.RESET)
        for lv in ALL_LEVELS:
            rec = p["levels"].get(str(lv["id"]), {})
            stars = rec.get("stars", 0)
            unlocked = is_unlocked(p, lv["id"])
            if unlocked:
                mark = (C.YELLOW + "★" * stars + C.GREY + "☆" * (3 - stars)
                        + C.RESET)
                name = C.WHITE + lv["title"] + C.RESET
            else:
                mark = C.GREY + "🔒   " + C.RESET
                name = C.GREY + lv["title"] + C.RESET
            print(f"  {C.BOLD}{lv['id']:>2}{C.RESET}  {mark}  {name}")
            print(C.GREY + f"        {lv['sub']}" + C.RESET)
        print(C.GREY + "  " + "─" * 58 + C.RESET)
        print(C.CYAN + "  e" + C.RESET + "  Endless Practice     "
              + C.CYAN + "b" + C.RESET + "  back")
        choice = ask(C.CYAN + "\n  choose a zone> " + C.RESET).strip().lower()
        if choice in ("b", "back", "quit", ""):
            return
        if choice == "e":
            endless_mode(p)
            continue
        if choice.isdigit():
            lid = int(choice)
            lv = next((l for l in ALL_LEVELS if l["id"] == lid), None)
            if not lv:
                continue
            if not is_unlocked(p, lid):
                print(C.RED + f"\n  Zone {lid} is locked — clear Zone {lid - 1} first."
                      + C.RESET)
                ask(C.GREY + "  press Enter…" + C.RESET)
                continue
            play_level(lv, p)


def how_to_play():
    clear()
    banner()
    print(C.BOLD + "  How to play\n" + C.RESET)
    for line in [
        "You are given a scenario. Type the PowerShell command that solves it.",
        "",
        C.BOLD + "  Nothing you type is executed." + C.RESET
        + " This is a recall game — it only",
        "  compares your answer against the lab. Safe to practise Remove-Item.",
        "",
        C.BOLD + "  At any prompt:" + C.RESET,
        "    hint   a nudge plus the first word (you can still score)",
        "    skip   reveal the answer and move on",
        "    quit   save and leave",
        "",
        C.BOLD + "  What counts as correct:" + C.RESET,
        "    · Cmdlets are CASE-INSENSITIVE, exactly like real PowerShell:",
        "      get-childitem == Get-ChildItem == GET-CHILDITEM.",
        "    · Aliases are accepted wherever the lab teaches them —",
        "      ls, dir and gci all satisfy a Get-ChildItem question.",
        "    · Parameters may be abbreviated if unambiguous: -Rec == -Recurse.",
        "    · Paths accept \\ or /, and a trailing slash is ignored.",
        "",
        C.BOLD + "  Scoring:" + C.RESET,
        "    First try, no hint  = 10 XP      With a hint = 6 XP",
        "    Later try           =  7 XP      3 misses reveals the answer.",
        "    Stars per zone: 3 = 90%+ perfect, 2 = 60%+, else 1.",
        "",
        "  Clear a zone to unlock the next. Cleared zones stay replayable.",
        f"  Progress saves to {SAVE}",
    ]:
        print("  " + line)
    ask(C.GREY + "\n  press Enter…" + C.RESET)


def main_menu():
    p = load_progress()
    while True:
        clear()
        banner()
        done = completed_count(p)
        print(C.GREY + "  Rank: " + C.RESET + C.MAGENTA + C.BOLD
              + rank_for(done) + C.RESET
              + C.GREY + "    Zones cleared: " + C.RESET + C.BOLD
              + f"{done}/{len(ALL_LEVELS)}" + C.RESET
              + C.GREY + "    XP: " + C.RESET + C.BOLD
              + str(p.get("total_xp", 0)) + C.RESET)
        print()
        studied = len([1 for v in p.get("lessons", {}).values()
                       if v.get("studied")])
        print("  " + C.BLUE + C.BOLD + "c" + C.RESET + "  📖 Classroom  "
              + C.GREY + f"(guided walkthrough — {studied}/{len(LESSONS)} studied)"
              + C.RESET)
        print("  " + C.CYAN + C.BOLD + "1" + C.RESET + "  Play  (choose a zone)")
        print("  " + C.CYAN + C.BOLD + "2" + C.RESET + "  Endless Practice")
        print("  " + C.CYAN + C.BOLD + "3" + C.RESET + "  How to play")
        print("  " + C.CYAN + C.BOLD + "4" + C.RESET + "  Reset progress")
        print("  " + C.CYAN + C.BOLD + "q" + C.RESET + "  Quit")
        choice = ask(C.CYAN + "\n  > " + C.RESET).strip().lower()
        if choice in ("c", "class", "classroom"):
            classroom(p)
        elif choice == "1":
            level_select(p)
        elif choice == "2":
            endless_mode(p)
        elif choice == "3":
            how_to_play()
        elif choice == "4":
            if ask(C.RED + "  Really wipe all progress? (yes/no) "
                   + C.RESET).strip().lower() == "yes":
                p = {"levels": {}, "total_xp": 0, "lessons": {}}
                save_progress(p)
        elif choice in ("q", "quit", "exit"):
            print(C.CYAN + "\n  Stay sharp, " + PSUSER + ". ⚡\n" + C.RESET)
            return


# --------------------------------------------------------------------------- #
#  Self-test — every stored solution must validate against its own checker.    #
# --------------------------------------------------------------------------- #
JUNK = ["", "   ", "hello", "asdf qwer", "Get-Nonsense", "Remove-Item -Recurse /"]


def selftest():
    """Two gates. Positive: every stored answer must satisfy its own checker.
    Negative: no checker may accept obvious junk — that would catch a validator
    so loose it passes anything, which a positive-only test cannot detect."""
    total = 0
    bad = []
    loose = []
    for lv in ALL_LEVELS:
        for exr in lv["ex"]:
            total += 1
            if not check(exr, exr["sol"]):
                bad.append(f"Zone {lv['id']}: {exr['sol']}")
            for junk in JUNK:
                if junk.strip() and junk != exr["sol"] and check(exr, junk):
                    loose.append(f"Zone {lv['id']}: {exr['sol']!r} accepts {junk!r}")
    print(f"self-test: {total - len(bad)}/{total} solutions validate "
          + ("(ALL PASS)" if not bad else "(FAILURES)"))
    for b in bad:
        print("  FAIL  " + b)
    print(f"anti-cheat: {total - len(loose)}/{total} checkers reject junk input "
          + ("(ALL PASS)" if not loose else "(TOO LOOSE)"))
    for l in loose:
        print("  LOOSE " + l)

    # Classroom gate: content complete, ids unique, non-standalone classes pair
    # with a zone, and every follow-along demo satisfies its own comparison.
    lfails = 0
    lcards = 0
    zone_ids = {l["id"] for l in ALL_LEVELS}
    seen = set()
    for ls in LESSONS:
        if ls["id"] in seen:
            lfails += 1
            print(f"  FAIL  duplicate class id {ls['id']}")
        seen.add(ls["id"])
        if not ls.get("standalone") and ls["id"] not in zone_ids:
            lfails += 1
            print(f"  FAIL  class {ls['id']} has no matching zone")
        for key in ("title", "sub", "intro", "recap", "cards"):
            if not ls.get(key):
                lfails += 1
                print(f"  FAIL  class {ls['id']} missing {key!r}")
        for cd in ls["cards"]:
            lcards += 1
            if not (cd.get("c") and cd.get("n") and cd.get("w")):
                lfails += 1
                print(f"  FAIL  class {ls['id']} card {cd.get('c')!r} incomplete")
            if cd.get("demo") and not _cmd_matches(cd["demo"], cd["demo"]):
                lfails += 1
                print(f"  FAIL  class {ls['id']} demo {cd['demo']!r} fails its own check")
    missing = sorted(zone_ids - seen)
    if missing:
        lfails += 1
        print(f"  FAIL  zones with no class: {missing}")
    print(f"classroom: {len(LESSONS)} classes / {lcards} cmdlet cards "
          + ("(ALL PASS)" if lfails == 0 else f"({lfails} FAILED)"))
    return 1 if (bad or loose or lfails) else 0


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    main_menu()


if __name__ == "__main__":
    main()
