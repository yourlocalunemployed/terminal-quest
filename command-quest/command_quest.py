#!/usr/bin/env python3
"""
COMMAND QUEST — a Linux command-line practice adventure.

A gamified, replayable terminal trainer built from the "Linux Command Line Lab".
You are given a scenario; you type the command you'd use; the game checks it and
gives feedback. It NEVER runs what you type — your practice `rm -rf /` harms
nothing. Pure recall drills + a final guided lab, with XP, ranks, stars and an
endless practice mode so you can keep sharpening after you finish.

Runs anywhere with Python 3 (standard library only). Tested on Debian.

Usage:
    python3 command_quest.py
    python3 command_quest.py --selftest   # verify every level's answers validate
    python3 command_quest.py --no-color
"""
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
#  Colour handling (auto-disables when piped or when NO_COLOR/--no-color set)  #
# --------------------------------------------------------------------------- #
_USE_COLOR = (os.environ.get("FORCE_COLOR") is not None) or (
    sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    and "--no-color" not in sys.argv)


class C:
    def _c(code: str) -> str:
        return code if _USE_COLOR else ""
    RESET = _c("\033[0m")
    BOLD = _c("\033[1m")
    DIM = _c("\033[2m")
    RED = _c("\033[91m")
    GREEN = _c("\033[92m")
    YELLOW = _c("\033[93m")
    BLUE = _c("\033[94m")
    MAGENTA = _c("\033[95m")
    CYAN = _c("\033[96m")
    WHITE = _c("\033[97m")
    GREY = _c("\033[90m")


USER = getpass.getuser()
SAVE = Path.home() / ".local" / "share" / "command-quest" / "progress.json"

# --------------------------------------------------------------------------- #
#  Validator: check a typed command against an exercise spec.                  #
#                                                                             #
#  An exercise validates one of two ways:                                     #
#   - "rx": a regex that must FULLMATCH the whitespace-normalised input.      #
#   - structured keys: cmd / fl (flag letters) / lo (--long opts) /           #
#     a (required positional args) / sudo / any / has (required substrings).  #
#  Flags are order-independent: "-la" == "-al" == "-l -a". Trailing slashes    #
#  on path args are ignored, and surrounding quotes on args are stripped.      #
# --------------------------------------------------------------------------- #
def _clean(tok: str) -> str:
    return tok.strip().strip('"').strip("'")


def _tokenize(norm: str):
    parts = norm.split()
    sudo = False
    if parts and parts[0] == "sudo":
        sudo, parts = True, parts[1:]
    cmd = parts[0] if parts else ""
    flags: set[str] = set()
    longopts: set[str] = set()
    args: list[str] = []
    for t in parts[1:]:
        if t.startswith("--"):
            longopts.add(t)
        elif t.startswith("-") and len(t) > 1:
            for ch in t[1:]:
                flags.add(ch)
        else:
            args.append(_clean(t))
    return sudo, cmd, flags, longopts, args


def _arg_present(required: str, got: list[str]) -> bool:
    r = required.rstrip("/")
    return any(g.rstrip("/") == r for g in got)


def check(ex: dict, raw: str) -> bool:
    norm = " ".join(raw.strip().split())
    if not norm:
        return False
    if "rx" in ex:
        flags = re.IGNORECASE if ex.get("rxi") else 0
        return re.fullmatch(ex["rx"], norm, flags) is not None
    sudo, cmd, fl, lo, args = _tokenize(norm)
    want = ex.get("cmd")
    if want:
        wants = want if isinstance(want, (list, tuple, set)) else [want]
        if cmd not in wants:
            return False
    if ex.get("sudo") and not sudo:
        return False
    if "fl" in ex and not set(ex["fl"]) <= fl:
        return False
    if "lo" in ex and not set(ex["lo"]) <= lo:
        return False
    for req in ex.get("a", []):
        if not _arg_present(req, args):
            return False
    if ex.get("any") and not args:
        return False
    for sub in ex.get("has", []):
        if sub not in norm:
            return False
    return True


# --------------------------------------------------------------------------- #
#  Content — every command from the lab, one scenario each, themed by level.   #
#  Keys: s=scenario, sol=canonical answer, e=explanation, o=sample output.     #
#  Validation keys as documented above.                                        #
# --------------------------------------------------------------------------- #
def ex(s, sol, e, o=None, **kw):
    d = {"s": s, "sol": sol, "e": e}
    if o is not None:
        d["o"] = o
    d.update(kw)
    return d


LEVELS = [
    {
        "id": 1, "title": "The Wayfinder's Trail", "rank": "Path Scout",
        "sub": "Navigation — know where you are and how to move.",
        "ex": [
            ex("You wake in an unmarked directory, disoriented. Print your current "
               "location to get your bearings.",
               "pwd", "pwd = Print Working Directory. Your 'you are here' pin.",
               o=f"/home/{USER}", cmd="pwd"),
            ex("A door stands before you. List what's inside this directory.",
               "ls", "ls lists the contents of the current directory.",
               o="Desktop  Documents  Downloads  Music  Pictures", cmd="ls",
               a=[]),
            ex("Some scrolls are hidden and their details concealed. List ALL files "
               "(including hidden) in long, detailed form.",
               "ls -la", "-l = long/detailed, -a = all (including dotfiles). Combine as -la.",
               o="drwxr-xr-x 2 %s %s 4096 Jun 24 10:00 .\n-rw-r--r-- 1 %s %s 1234 "
                 "Jun 24 day1.txt" % (USER, USER, USER, USER),
               cmd="ls", fl="la"),
            ex("Enter the chamber named Documents.",
               "cd Documents", "cd = Change Directory. Give it the folder name.",
               cmd="cd", a=["Documents"]),
            ex("This chamber is a dead end. Step back up to the parent directory.",
               "cd ..", "'..' always means the parent (one level up).",
               cmd="cd", a=[".."]),
            ex("You're lost deep in the tree. Teleport straight back to your Home.",
               "cd ~", "~ is your home directory. `cd` with no argument goes home too.",
               rx=r"cd(\s+~)?"),
            ex("You need the directory you were in a moment ago — not home, the "
               "*previous* one.",
               "cd -", "cd - jumps to your previous working directory (a toggle).",
               cmd="cd", a=["-"]),
        ],
    },
    {
        "id": 2, "title": "The Builder's Forge", "rank": "Filesmith",
        "sub": "Files & directories — create, copy, move, destroy.",
        "ex": [
            ex("Forge a new folder named projects.",
               "mkdir projects", "mkdir = make directory.", cmd="mkdir", a=["projects"]),
            ex("Carve the nested path work/2026/reports in a single command.",
               "mkdir -p work/2026/reports",
               "-p makes parent directories as needed, in one shot.",
               cmd="mkdir", fl="p", a=["work/2026/reports"]),
            ex("Conjure an empty file called notes.txt.",
               "touch notes.txt", "touch creates an empty file (or updates its timestamp).",
               cmd="touch", a=["notes.txt"]),
            ex("Duplicate file.txt into a second file named backup.txt.",
               "cp file.txt backup.txt", "cp SOURCE DEST copies a file.",
               cmd="cp", a=["file.txt", "backup.txt"]),
            ex("Copy the whole folder site/ into backup/ — contents and all.",
               "cp -r site/ backup/", "-r = recursive, required to copy a directory tree.",
               cmd="cp", fl="r", a=["site", "backup"]),
            ex("Rename old.txt to new.txt.",
               "mv old.txt new.txt", "mv both moves AND renames (same operation).",
               cmd="mv", a=["old.txt", "new.txt"]),
            ex("Destroy the file junk.txt. (No recycle bin — it's gone.)",
               "rm junk.txt", "rm removes a file permanently. No undo.",
               cmd="rm", a=["junk.txt"]),
            ex("Wipe out the folder temp and everything inside it.",
               "rm -r temp", "-r removes a directory and all its contents. Handle with care.",
               cmd="rm", fl="r", a=["temp"]),
            ex("Remove the folder empty_dir — but only because it's already empty.",
               "rmdir empty_dir", "rmdir only deletes an EMPTY directory (a safety net).",
               cmd="rmdir", a=["empty_dir"]),
        ],
    },
    {
        "id": 3, "title": "The Scribe's Archive", "rank": "Archivist",
        "sub": "Viewing & editing files — read and write without a GUI.",
        "ex": [
            ex("Read the entire contents of notes.txt onto the screen.",
               "cat notes.txt", "cat dumps a whole file to stdout.",
               o="Line 1\nLine 2\nLine 3", cmd="cat", a=["notes.txt"]),
            ex("Open bigfile.log so you can scroll it one page at a time.",
               "less bigfile.log", "less = paged viewer. Press q to quit.",
               cmd="less", a=["bigfile.log"]),
            ex("Peek at just the first 10 lines of data.csv.",
               "head data.csv", "head shows the first 10 lines by default.",
               cmd="head", a=["data.csv"]),
            ex("Now show only the first 5 lines of data.csv.",
               "head -n 5 data.csv", "-n N limits head/tail to N lines.",
               cmd="head", fl="n", a=["5", "data.csv"]),
            ex("Show the last 10 lines of data.csv.",
               "tail data.csv", "tail shows the last 10 lines by default.",
               cmd="tail", a=["data.csv"]),
            ex("Watch /var/log/syslog live as new lines are written.",
               "tail -f /var/log/syslog", "-f = follow: stream new lines as they arrive.",
               cmd="tail", fl="f", a=["/var/log/syslog"]),
            ex("Open todo.txt in the beginner-friendly terminal editor.",
               "nano todo.txt", "nano is a simple editor. ^O saves, ^X exits.",
               cmd="nano", a=["todo.txt"]),
            ex("Write the word online into a new file status.txt (overwriting it).",
               "echo online > status.txt", "> redirects output into a file, overwriting it.",
               rx=r"echo\s+[\"']?online[\"']?\s*>\s*status\.txt"),
            ex("Append the word offline to status.txt without erasing what's there.",
               "echo offline >> status.txt", ">> appends instead of overwriting.",
               rx=r"echo\s+[\"']?offline[\"']?\s*>>\s*status\.txt"),
        ],
    },
    {
        "id": 4, "title": "The Observatory", "rank": "Sysseer",
        "sub": "System information — read the machine's vital signs.",
        "ex": [
            ex("Reveal your current username.",
               "whoami", "whoami prints the effective username.", o=USER, cmd="whoami"),
            ex("Show this computer's hostname.",
               "hostname", "hostname prints the machine's name.", o="debian",
               cmd="hostname"),
            ex("Show full kernel and system information in one line.",
               "uname -a", "-a = all: kernel, hostname, version, architecture.",
               o="Linux debian 6.12.94+deb13-amd64 #1 SMP ... x86_64 GNU/Linux",
               cmd="uname", fl="a"),
            ex("How long has the system been running? Show uptime.",
               "uptime", "uptime shows time since boot and load averages.",
               o=" 14:22:31 up 3 days,  2:14,  1 user,  load average: 0.11, 0.09, 0.05",
               cmd="uptime"),
            ex("Show the current date and time.",
               "date", "date prints the system clock.", cmd="date"),
            ex("Show disk usage in human-readable sizes.",
               "df -h", "-h = human-readable (G/M instead of raw blocks).",
               o="Filesystem  Size  Used Avail Use% Mounted on\n/dev/sda1    50G   12G   38G  24% /",
               cmd="df", fl="h"),
            ex("Show the total size of your ~/Documents folder.",
               "du -sh ~/Documents", "-s = summary total, -h = human-readable.",
               o="1.4G\t/home/%s/Documents" % USER, cmd="du", fl="sh", a=["~/Documents"]),
            ex("Show RAM and swap usage in human-readable form.",
               "free -h", "free -h shows memory use at a glance.",
               o="               total   used   free\nMem:            15Gi  3.2Gi   11Gi",
               cmd="free", fl="h"),
            ex("List every storage device and its partitions.",
               "lsblk", "lsblk = list block devices, as a tree.",
               o="NAME   SIZE TYPE MOUNTPOINTS\nsda     50G disk\n└─sda1  50G part /",
               cmd="lsblk"),
            ex("Show the CPU details (cores, model, architecture).",
               "lscpu", "lscpu prints CPU architecture info.", cmd="lscpu"),
        ],
    },
    {
        "id": 5, "title": "The Gatekeeper's Keep", "rank": "Keeper of Keys",
        "sub": "Users & permissions — who may read, write and rule.",
        "ex": [
            ex("report.txt is world-writable — dangerous. Set it to 644 "
               "(owner read/write, everyone else read-only).",
               "chmod 644 report.txt", "chmod sets permissions; 644 = rw-r--r--.",
               cmd="chmod", a=["644", "report.txt"]),
            ex("Your script deploy.sh won't run. Make it executable.",
               "chmod +x deploy.sh", "+x adds the execute bit so a script can run.",
               cmd="chmod", a=["+x", "deploy.sh"]),
            ex("Hand ownership of secret.txt to the user admin.",
               "chown admin secret.txt", "chown USER FILE changes the file's owner.",
               cmd="chown", a=["admin", "secret.txt"]),
            ex("The system says 'Permission denied' refreshing packages. Re-run the "
               "package update with administrator power.",
               "sudo apt update", "sudo runs a single command as the superuser (root).",
               rx=r"sudo\s+apt(-get)?\s+update"),
            ex("Switch to the root user account entirely.",
               "su root", "su switches user; `su root` (or `su -`) becomes root.",
               rx=r"su(\s+(root|-))?"),
            ex("Change your own login password.",
               "passwd", "passwd changes the current user's password.", cmd="passwd"),
            ex("List which groups your user belongs to.",
               "groups", "groups shows your group memberships.",
               o="%s sudo docker" % USER, cmd="groups"),
            ex("Show your numeric user ID and every group, all in one line.",
               "id", "id prints uid, gid and group list.",
               o="uid=1000(%s) gid=1000(%s) groups=1000(%s),27(sudo)" % (USER, USER, USER),
               cmd="id"),
        ],
    },
    {
        "id": 6, "title": "The Beast Pens", "rank": "Beastmaster",
        "sub": "Process management — tame and slay running programs.",
        "ex": [
            ex("Show every running process with full detail.",
               "ps aux", "ps aux = all processes, user-oriented, with detail.",
               o="USER  PID %%CPU %%MEM COMMAND\n%s 9791  0.1  0.2 bash" % USER,
               rx=r"ps\s+-?aux"),
            ex("Among all processes, find the one running your bash shell.",
               "ps aux | grep bash", "Pipe ps into grep to filter by name.",
               o="%s 9791  0.1  0.2 bash" % USER,
               rx=r"ps\s+-?aux\s*\|\s*grep\s+bash"),
            ex("Open a live, self-updating view of processes and CPU/RAM.",
               "top", "top is the built-in live process monitor. q to quit.",
               cmd="top"),
            ex("A frozen app has PID 4321. Stop it politely by its PID.",
               "kill 4321", "kill sends SIGTERM (a polite 'please stop') by default.",
               cmd="kill", a=["4321"]),
            ex("It ignored you. Force-kill PID 4321 so it cannot refuse.",
               "kill -9 4321", "-9 sends SIGKILL — an unignorable, immediate kill.",
               cmd="kill", fl="9", a=["4321"]),
            ex("Slay every process named firefox, by name.",
               "pkill firefox", "pkill kills processes matching a name.",
               cmd="pkill", a=["firefox"]),
            ex("List the background jobs in this terminal.",
               "jobs", "jobs shows background/suspended jobs of this shell.",
               o="[1]+  Running    sleep 30 &", cmd="jobs"),
            ex("Bring background job number 1 to the foreground.",
               "fg %1", "fg %N resumes job N in the foreground.",
               cmd="fg", a=["%1"]),
            ex("Launch `sleep 60` so it runs in the background and frees your prompt.",
               "sleep 60 &", "A trailing & runs the command in the background.",
               rx=r"sleep\s+60\s*&"),
            ex("A command is running away in your terminal. Stop it NOW "
               "(type the keystroke).",
               "Ctrl + C", "Ctrl+C sends SIGINT to interrupt the foreground command.",
               rx=r"(ctrl\s*[\+\-]?\s*c|\^c)", rxi=True),
            ex("Pause/suspend the currently running command (type the keystroke).",
               "Ctrl + Z", "Ctrl+Z suspends the foreground command (resume with fg/bg).",
               rx=r"(ctrl\s*[\+\-]?\s*z|\^z)", rxi=True),
        ],
    },
    {
        "id": 7, "title": "The Signal Spire", "rank": "Netrunner",
        "sub": "Networking — reach across the wire.",
        "ex": [
            ex("Show all network interfaces and their IP addresses.",
               "ip a", "`ip a` (ip address) lists interfaces and their IPs.",
               o="2: eth0: <BROADCAST> ...\n    inet 192.168.1.20/24", rx=r"ip\s+a(ddr)?"),
            ex("Send exactly 4 ping packets to google.com, then stop.",
               "ping -c 4 google.com", "-c N sends N packets instead of pinging forever.",
               o="64 bytes from google.com: icmp_seq=1 ttl=116 time=12.3 ms\n"
                 "4 packets transmitted, 4 received, 0%% packet loss",
               cmd="ping", fl="c", a=["4", "google.com"]),
            ex("Fetch the contents of https://example.com straight to your screen.",
               "curl https://example.com", "curl transfers data from a URL to stdout.",
               cmd="curl", a=["https://example.com"]),
            ex("Download the file at https://example.com/file.zip.",
               "wget https://example.com/file.zip", "wget downloads a URL to a file.",
               cmd="wget", a=["https://example.com/file.zip"]),
            ex("List all listening TCP and UDP ports, numeric, no name lookups.",
               "ss -tuln", "-t tcp, -u udp, -l listening, -n numeric.",
               o="Netid State  Local Address:Port\ntcp   LISTEN 0.0.0.0:22",
               cmd="ss", fl="tuln"),
            ex("Trace the network path your packets take to google.com.",
               "traceroute google.com", "traceroute shows each hop to the destination.",
               cmd="traceroute", a=["google.com"]),
            ex("Look up the DNS records for google.com.",
               "nslookup google.com", "nslookup queries DNS for a domain.",
               o="Name:   google.com\nAddress: 142.250.70.206",
               cmd="nslookup", a=["google.com"]),
            ex("Connect over SSH as user admin to the host 192.168.1.10.",
               "ssh admin@192.168.1.10", "ssh user@host opens a secure remote shell.",
               cmd="ssh", a=["admin@192.168.1.10"]),
            ex("Securely copy report.txt to admin's home on 192.168.1.10.",
               "scp report.txt admin@192.168.1.10:~/", "scp copies files over SSH.",
               rx=r"scp\s+report\.txt\s+admin@192\.168\.1\.10:~?/?"),
        ],
    },
    {
        "id": 8, "title": "The Alchemy Lab", "rank": "Package Alchemist",
        "sub": "Package management — install, brew and purge software.",
        "ex": [
            ex("Refresh the list of available packages (do this before installing).",
               "sudo apt update", "apt update refreshes the package index. Needs sudo.",
               rx=r"sudo\s+apt(-get)?\s+update"),
            ex("Install every available update for your system.",
               "sudo apt upgrade", "apt upgrade installs pending updates.",
               rx=r"sudo\s+apt(-get)?\s+upgrade"),
            ex("Install the package vlc.",
               "sudo apt install vlc", "apt install PKG installs software.",
               rx=r"sudo\s+apt(-get)?\s+install\s+vlc"),
            ex("Uninstall the package vlc.",
               "sudo apt remove vlc", "apt remove PKG uninstalls software.",
               rx=r"sudo\s+apt(-get)?\s+remove\s+vlc"),
            ex("Clean up packages that were auto-installed and are no longer needed.",
               "sudo apt autoremove", "autoremove prunes orphaned dependencies.",
               rx=r"sudo\s+apt(-get)?\s+autoremove"),
            ex("Search the repositories for anything matching htop.",
               "apt search htop", "apt search finds packages by name/keyword.",
               rx=r"(sudo\s+)?apt\s+search\s+htop"),
            ex("Show the detailed description of the package htop.",
               "apt show htop", "apt show prints package metadata.",
               rx=r"(sudo\s+)?apt\s+show\s+htop"),
            ex("List every package currently installed on the system.",
               "dpkg -l", "dpkg -l lists installed packages.", cmd="dpkg", fl="l"),
        ],
    },
    {
        "id": 9, "title": "The Oracle's Labyrinth", "rank": "Oracle",
        "sub": "Searching & filtering — find anything, filter everything.",
        "ex": [
            ex("Find every file ending in .txt anywhere under your home folder (~).",
               "find ~ -name \"*.txt\"", "find PATH -name PATTERN searches a tree by name.",
               o="/home/%s/notes/day1.txt" % USER,
               rx=r"find\s+~\s+-name\s+[\"']?\*\.txt[\"']?"),
            ex("Find ONLY files (not directories) named *.log under the current folder.",
               "find . -type f -name \"*.log\"", "-type f restricts to files (d = dirs).",
               rx=r"find\s+\.\s+-type\s+f\s+-name\s+[\"']?\*\.log[\"']?"),
            ex("Search for the word error inside the file server.log.",
               "grep error server.log", "grep PATTERN FILE searches text in a file.",
               o="server.log: connection error at 14:03", cmd="grep",
               a=["error", "server.log"]),
            ex("Search recursively for the word secret in the folder ~/vault.",
               "grep -r secret ~/vault", "-r recurses through every file in a folder.",
               cmd="grep", fl="r", a=["secret", "~/vault"]),
            ex("Search case-insensitively for hello in notes.txt (match Hello, HELLO...).",
               "grep -i hello notes.txt", "-i makes the match case-insensitive.",
               cmd="grep", fl="i", a=["hello", "notes.txt"]),
            ex("Search for error in app.log and show the line numbers of each match.",
               "grep -n error app.log", "-n prefixes each match with its line number.",
               cmd="grep", fl="n", a=["error", "app.log"]),
            ex("Count how many lines are in the file access.txt.",
               "wc -l access.txt", "wc -l counts lines.",
               rx=r"(wc\s+-l\s+access\.txt|cat\s+access\.txt\s*\|\s*wc\s+-l)"),
            ex("Sort the lines of names.txt into alphabetical order.",
               "sort names.txt", "sort orders lines alphabetically (or -n numerically).",
               cmd="sort", a=["names.txt"]),
            ex("Sort names.txt and collapse duplicate lines into one each.",
               "sort names.txt | uniq", "uniq removes ADJACENT duplicates — sort first.",
               rx=r"(sort\s+names\.txt\s*\|\s*uniq|sort\s+-u\s+names\.txt)"),
            ex("Extract just the usernames (the 1st colon-separated field) from "
               "/etc/passwd.",
               "cut -d: -f1 /etc/passwd", "-d sets the delimiter, -f picks the field(s).",
               o="root\ndaemon\n%s" % USER, cmd="cut", fl="df", a=["/etc/passwd"]),
            ex("List the files here and keep only the lines containing '.txt'.",
               "ls | grep .txt", "A pipe | feeds one command's output into another.",
               rx=r"ls(\s+-\w+)?\s*\|\s*grep\s+[\"']?\.?txt[\"']?"),
        ],
    },
    {
        "id": 10, "title": "The Sage's Sanctum", "rank": "Shell Sage",
        "sub": "Getting help — you never memorise everything; you look it up.",
        "ex": [
            ex("Open the full manual page for the ls command.",
               "man ls", "man opens the manual. Arrow keys scroll, q quits.",
               o="LS(1)  User Commands\nNAME\n       ls - list directory contents",
               cmd="man", a=["ls"]),
            ex("Show the quick summary of options for the tar command.",
               "tar --help", "--help prints a fast option summary for most commands.",
               cmd="tar", lo=["--help"]),
            ex("Get the one-line description of what grep is.",
               "whatis grep", "whatis gives a one-line summary from the man database.",
               o="grep (1) - print lines that match patterns", cmd="whatis", a=["grep"]),
            ex("You forget the command for something. Search help for the keyword "
               "network.",
               "apropos network", "apropos searches man page descriptions by keyword.",
               cmd="apropos", a=["network"]),
            ex("Find out whether ls is a program, a shell builtin, or an alias.",
               "type ls", "type tells you how the shell will interpret a name.",
               o="ls is aliased to `ls --color=auto'", cmd="type", a=["ls"]),
            ex("Show the full filesystem path of the python3 executable.",
               "which python3", "which locates an executable in your PATH.",
               o="/usr/bin/python3", cmd="which", a=["python3"]),
            ex("Open the longer 'info' documentation for coreutils.",
               "info coreutils", "info is a more detailed, hyperlinked doc system.",
               cmd="info", a=["coreutils"]),
        ],
    },
]

# The Final Lab — the guided exercises from Section 12, as multi-step challenges.
FINAL = {
    "id": 11, "title": "The Final Trials", "rank": "Root Wizard",
    "sub": "The real lab — chain what you've learned into full tasks.",
    "ex": [
        ex("TRIAL 1 · Explore your system — reveal your username.",
           "whoami", "Step 1 of the system-explore lab.", cmd="whoami",
           group="Trial 1 — Explore Your System"),
        ex("Print the directory you're currently in.",
           "pwd", "Step 2.", cmd="pwd", group="Trial 1 — Explore Your System"),
        ex("List everything (including hidden, detailed) in your home folder.",
           "ls -la ~", "Step 3 — target your home with ~.", cmd="ls", fl="la",
           a=["~"], group="Trial 1 — Explore Your System"),
        ex("Check how much free disk space you have (human-readable).",
           "df -h", "Step 4.", cmd="df", fl="h",
           group="Trial 1 — Explore Your System"),

        ex("TRIAL 2 · Build a project — create a folder MyProject in your home.",
           "mkdir ~/MyProject", "Step 1.", cmd="mkdir", a=["~/MyProject"],
           group="Trial 2 — Build a Folder Structure"),
        ex("Inside it, create BOTH src and docs in one command.",
           "mkdir -p ~/MyProject/{src,docs}", "Step 2 — brace expansion or two args.",
           rx=r"mkdir\s+(-p\s+)?(~/MyProject/\{src,docs\}"
              r"|~/MyProject/src\s+~/MyProject/docs)",
           group="Trial 2 — Build a Folder Structure"),
        ex("Write the word hello into ~/MyProject/docs/README.txt (overwrite).",
           "echo hello > ~/MyProject/docs/README.txt", "Step 3 — redirect with >.",
           rx=r"echo\s+[\"']?hello[\"']?\s*>\s*~?/?MyProject/docs/README\.txt",
           group="Trial 2 — Build a Folder Structure"),
        ex("Print that README.txt back to confirm it.",
           "cat ~/MyProject/docs/README.txt", "Step 4.", cmd="cat",
           a=["~/MyProject/docs/README.txt"], o="hello",
           group="Trial 2 — Build a Folder Structure"),

        ex("TRIAL 3 · Find & search — find all .txt files in your home folder.",
           "find ~ -name \"*.txt\"", "Step 1.",
           rx=r"find\s+~\s+-name\s+[\"']?\*\.txt[\"']?",
           group="Trial 3 — Find and Search"),
        ex("Search recursively for the word project under ~/MyProject.",
           "grep -r project ~/MyProject", "Step 2.", cmd="grep", fl="r",
           a=["project", "~/MyProject"], group="Trial 3 — Find and Search"),
        ex("Count how many items are listed in ~/MyProject/docs.",
           "ls ~/MyProject/docs | wc -l", "Step 3 — pipe ls into wc -l.",
           rx=r"ls\s+(-1\s+)?~/MyProject/docs\s*\|\s*wc\s+-l",
           group="Trial 3 — Find and Search"),

        ex("TRIAL 4 · Monitor — show RAM and swap usage.",
           "free -h", "Step 1.", cmd="free", fl="h",
           group="Trial 4 — Monitor Your System"),
        ex("Find your bash shell among the running processes.",
           "ps aux | grep bash", "Step 2.", rx=r"ps\s+-?aux\s*\|\s*grep\s+bash",
           group="Trial 4 — Monitor Your System"),
        ex("Show how long the system has been up.",
           "uptime", "Step 3.", cmd="uptime", group="Trial 4 — Monitor Your System"),

        ex("TRIAL 5 · Permissions — make ~/myscript.sh executable.",
           "chmod +x ~/myscript.sh", "Step 1.", cmd="chmod",
           a=["+x", "~/myscript.sh"], group="Trial 5 — Permissions Challenge"),
        ex("Run the script from the current directory.",
           "./myscript.sh", "Step 2 — ./ runs a file in the current folder.",
           rx=r"\./myscript\.sh", o="Hello from my script!",
           group="Trial 5 — Permissions Challenge"),
    ],
}

ALL_LEVELS = LEVELS + [FINAL]
RANKS = ["Boot-Sector Newbie"] + [lv["rank"] for lv in ALL_LEVELS]

# --------------------------------------------------------------------------- #
#  Presentation helpers                                                        #
# --------------------------------------------------------------------------- #
def clear():
    if sys.stdout.isatty():
        os.system("clear")


def wrap(t, indent=""):
    return "\n".join(textwrap.fill(line, width=76, initial_indent=indent,
                                   subsequent_indent=indent) or line
                     for line in t.split("\n"))


def banner():
    art = r"""
   ____                                          _   ___                  _
  / ___|___  _ __ ___  _ __ ___   __ _ _ __   __| | / _ \ _   _  ___  ___| |_
 | |   / _ \| '_ ` _ \| '_ ` _ \ / _` | '_ \ / _` || | | | | | |/ _ \/ __| __|
 | |__| (_) | | | | | | | | | | | (_| | | | | (_| || |_| | |_| |  __/\__ \ |_
  \____\___/|_| |_| |_|_| |_| |_|\__,_|_| |_|\__,_| \__\_\\__,_|\___||___/\__|
"""
    print(C.CYAN + C.BOLD + art + C.RESET)
    print(C.GREY + "        a Linux command-line adventure  ·  " + C.RESET
          + C.GREEN + "🐧 nothing you type is ever executed\n" + C.RESET)


def rank_for(completed_count):
    return RANKS[min(completed_count, len(RANKS) - 1)]


# --------------------------------------------------------------------------- #
#  Progress persistence                                                        #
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
    except Exception as e:
        print(C.RED + f"(could not save progress: {e})" + C.RESET)


def completed_count(p):
    return sum(1 for v in p["levels"].values() if v.get("stars", 0) > 0)


def is_unlocked(p, level_id):
    if level_id == 1:
        return True
    prev = p["levels"].get(str(level_id - 1))
    return bool(prev and prev.get("stars", 0) > 0)


# --------------------------------------------------------------------------- #
#  Core gameplay                                                               #
# --------------------------------------------------------------------------- #
def ask(prompt):
    """Read a line, treating Ctrl+C / EOF as an escape hatch."""
    try:
        return input(prompt)
    except (KeyboardInterrupt, EOFError):
        return "quit"


def play_exercise(exr, idx, total):
    """Run one scenario. Returns ('ok'|'skip'|'quit', xp_earned)."""
    if exr.get("group"):
        # print a chapter banner when the group changes (handled by caller flag)
        pass
    print()
    print(C.GREY + f"  [{idx}/{total}]" + C.RESET + "  "
          + C.DIM + "type your command · " + C.RESET
          + C.YELLOW + "hint" + C.RESET + C.DIM + " · " + C.RESET
          + C.YELLOW + "skip" + C.RESET + C.DIM + " · " + C.RESET
          + C.YELLOW + "quit" + C.RESET)
    print(C.WHITE + C.BOLD + wrap("  ⚔  " + exr["s"]) + C.RESET)

    tries = 0
    used_hint = False
    while True:
        raw = ask(C.CYAN + f"\n  {USER}@quest" + C.MAGENTA + "$ " + C.RESET)
        cmd = raw.strip().lower()

        if cmd == "quit":
            return "quit", 0
        if cmd == "skip":
            print(C.YELLOW + "  ↳ skipped. The answer was: " + C.BOLD
                  + exr["sol"] + C.RESET)
            print(C.GREY + wrap("     " + exr["e"]) + C.RESET)
            return "skip", 0
        if cmd == "hint":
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

        # wrong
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
    print(C.MAGENTA + C.BOLD + f"  ⟪ Level {level['id']} · {level['title']} ⟫"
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
        if exr.get("group") and exr["group"] != last_group:
            last_group = exr["group"]
            print("\n" + C.BLUE + C.BOLD + "  ▶ " + last_group + C.RESET)
        result, gained = play_exercise(exr, i, total)
        if result == "quit":
            print(C.YELLOW + "\n  Progress saved. Come back anytime, "
                  + USER + ". 🐧" + C.RESET)
            p["total_xp"] = p.get("total_xp", 0) + xp
            save_progress(p)
            return "quit"
        xp += gained
        if gained == 10:
            perfects += 1

    # scoring
    stars = 3 if perfects >= total * 0.9 else 2 if perfects >= total * 0.6 else 1
    p["total_xp"] = p.get("total_xp", 0) + xp
    if not endless:
        rec = p["levels"].get(str(level["id"]), {})
        rec["stars"] = max(rec.get("stars", 0), stars)
        rec["best_xp"] = max(rec.get("best_xp", 0), xp)
        p["levels"][str(level["id"])] = rec
    save_progress(p)

    print("\n" + C.GREEN + C.BOLD + "  ═══ Level complete! ═══" + C.RESET)
    print(f"  XP this run: {C.BOLD}{xp}{C.RESET}    "
          f"Perfect answers: {C.BOLD}{perfects}/{total}{C.RESET}")
    print("  Rating: " + C.YELLOW + "★" * stars + C.GREY + "☆" * (3 - stars)
          + C.RESET)
    if not endless:
        new_rank = rank_for(completed_count(p))
        print("  Rank: " + C.MAGENTA + C.BOLD + new_rank + C.RESET
              + f"    Total XP: {C.BOLD}{p['total_xp']}{C.RESET}")
        nxt = level["id"] + 1
        if any(l["id"] == nxt for l in ALL_LEVELS):
            print(C.CYAN + f"  🔓 Level {nxt} unlocked!" + C.RESET)
        else:
            print(C.CYAN + "  🏆 You've cleared every level — you are a "
                  + C.BOLD + "Root Wizard" + C.RESET + C.CYAN
                  + "! Try Endless Practice to stay sharp." + C.RESET)
    ask(C.GREY + "\n  press Enter to continue…" + C.RESET)
    return "done"


def endless_mode(p):
    unlocked = [l for l in ALL_LEVELS if is_unlocked(p, l["id"])]
    pool = [e for l in unlocked for e in l["ex"]]
    quiz = {"id": 0, "title": "Endless Practice", "rank": "",
            "sub": f"{len(pool)} random drills from every level you've unlocked. "
                   "No unlocks, just reps — the way muscle memory is built.",
            "ex": random.sample(pool, min(15, len(pool)))}
    play_level(quiz, p, endless=True)


# --------------------------------------------------------------------------- #
#  CLASSROOM — the guided walkthrough.                                          #
#  Purely additive: teaches each command the way the lab document does          #
#  (what it is · why · syntax · worked example · gotcha), then lets you type    #
#  it once to build muscle memory. Nothing here touches the challenge.          #
#  Keys: c=command, n=full name, w=what it does, syn=syntax, demo=type-this,    #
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
        "id": 1, "title": "Navigation", "sub": "Know where you are, and how to move.",
        "intro": "The file system is a tree that starts at root (/). Everything lives "
                 "somewhere inside it. Before you can do anything useful, you need two "
                 "skills: finding out where you are, and moving somewhere else.",
        "cards": [
            card("pwd", "Print Working Directory",
                 "Prints the full path of the directory you are currently in.",
                 syn="pwd", demo="pwd", o=f"/home/{USER}",
                 tip="Your 'you are here' pin. When you feel lost, run this first."),
            card("ls", "List",
                 "Lists the contents of the current directory.",
                 syn="ls [directory]", demo="ls",
                 o="Desktop  Documents  Downloads  Music  Pictures"),
            card("ls -la", "List — long, all",
                 "Lists ALL files including hidden ones, in long detailed form.",
                 syn="ls -la", demo="ls -la",
                 o="drwxr-xr-x 2 %s %s 4096 Jun 24 10:00 .\n"
                   "-rw-r--r-- 1 %s %s 1234 Jun 24 10:00 day1.txt" % (USER, USER, USER, USER),
                 tip="-l = long listing, -a = all (files starting with . are hidden). "
                     "Flags combine: -la is the same as -l -a and as -al."),
            card("cd", "Change Directory",
                 "Moves you into another directory.",
                 syn="cd <directory>", demo="cd Documents",
                 tip="Press Tab while typing a name to auto-complete it. Press Tab "
                     "twice to list every possibility. This saves enormous typing."),
            card("cd ..", "Change Directory — up",
                 "Moves up one level, to the parent directory.",
                 syn="cd ..", demo="cd ..",
                 tip="'..' always means 'the directory above me'. '.' means 'right here'."),
            card("cd ~", "Change Directory — home",
                 "Jumps straight back to your home directory from anywhere.",
                 syn="cd ~", demo="cd ~",
                 tip="~ is shorthand for /home/" + USER + ". Plain `cd` with no argument "
                     "goes home too."),
            card("cd -", "Change Directory — back",
                 "Returns to the previous directory you were in — a toggle.",
                 syn="cd -", demo="cd -",
                 tip="Run it twice and you're back where you started. Handy when "
                     "bouncing between two distant folders."),
        ],
        "recap": "pwd tells you where. ls tells you what's here. cd takes you "
                 "elsewhere — with .. for up, ~ for home, and - for back.",
    },
    {
        "id": 2, "title": "Files & Directories",
        "sub": "Create, copy, move and destroy.",
        "intro": "These nine commands cover the entire life cycle of a file or folder. "
                 "Two of them are irreversible, so read the warnings.",
        "cards": [
            card("mkdir", "Make Directory", "Creates a new directory.",
                 syn="mkdir <name>", demo="mkdir projects"),
            card("mkdir -p", "Make Directory — parents",
                 "Creates a nested path, making every parent directory as needed.",
                 syn="mkdir -p <path>", demo="mkdir -p work/2026/reports",
                 tip="Without -p, mkdir fails if the parent doesn't exist. With -p it "
                     "also stays silent if the directory is already there."),
            card("touch", "Touch",
                 "Creates an empty file, or updates the timestamp of an existing one.",
                 syn="touch <file>", demo="touch notes.txt"),
            card("cp", "Copy", "Copies a file to a new name or location.",
                 syn="cp <source> <destination>", demo="cp file.txt backup.txt",
                 tip="Source first, destination second — the same order as mv."),
            card("cp -r", "Copy — recursive",
                 "Copies an entire directory and everything inside it.",
                 syn="cp -r <dir> <destination>", demo="cp -r site/ backup/",
                 tip="-r (recursive) is required for directories. Without it cp refuses "
                     "and tells you it omitted the directory."),
            card("mv", "Move", "Moves a file — and renames it, since those are the "
                 "same operation in Linux.",
                 syn="mv <source> <destination>", demo="mv old.txt new.txt",
                 tip="Moving within one directory = renaming. There is no separate "
                     "rename command."),
            card("rm", "Remove", "Deletes a file permanently.",
                 syn="rm <file>", demo="rm junk.txt",
                 warn="There is NO recycle bin. A deleted file is gone immediately."),
            card("rm -r", "Remove — recursive",
                 "Deletes a directory and everything inside it.",
                 syn="rm -r <directory>", demo="rm -r temp",
                 warn="The most dangerous command you will learn. Read the path twice "
                      "before pressing Enter — especially if sudo is in front of it."),
            card("rmdir", "Remove Directory",
                 "Deletes a directory only if it is completely empty.",
                 syn="rmdir <directory>", demo="rmdir empty_dir",
                 tip="Safer than rm -r: it refuses if anything is inside, which makes it "
                     "a useful check that a folder really is empty."),
        ],
        "recap": "mkdir/touch make, cp copies, mv moves and renames, rm deletes. "
                 "-r means 'and everything inside'. rm has no undo.",
    },
    {
        "id": 3, "title": "Viewing & Editing Files",
        "sub": "Read and write without ever opening a GUI.",
        "intro": "You can read, search and edit any text file straight from the "
                 "terminal. Which tool you reach for depends on how big the file is "
                 "and whether you want to change it.",
        "cards": [
            card("cat", "Concatenate",
                 "Prints the whole file to the screen at once.",
                 syn="cat <file>", demo="cat notes.txt", o="I am learning Linux!",
                 tip="Perfect for short files. On a huge log it floods your screen — "
                     "use less instead."),
            card("less", "Less",
                 "Views a file one page at a time, scrollable.",
                 syn="less <file>", demo="less bigfile.log",
                 tip="Arrow keys or Page Up/Down to scroll, / to search, q to quit. "
                     "The name is a joke — it improved on an older tool called `more`."),
            card("head", "Head", "Shows the first 10 lines of a file.",
                 syn="head <file>", demo="head file.txt"),
            card("head -n", "Head — n lines",
                 "Shows the first N lines instead of 10.",
                 syn="head -n <count> <file>", demo="head -n 5 file.txt"),
            card("tail", "Tail", "Shows the last 10 lines of a file.",
                 syn="tail <file>", demo="tail file.txt",
                 tip="Usually more useful than head on logs — the newest entries are "
                     "at the bottom."),
            card("tail -f", "Tail — follow",
                 "Follows a file live, printing new lines as they are written.",
                 syn="tail -f <file>", demo="tail -f /var/log/syslog",
                 tip="The single most useful troubleshooting command there is. Watch a "
                     "log while you reproduce a problem. Ctrl+C to stop."),
            card("nano", "Nano", "A simple, beginner-friendly terminal text editor.",
                 syn="nano <file>", demo="nano notes.txt",
                 tip="Ctrl+O saves (then Enter to confirm), Ctrl+X exits. The ^ symbols "
                     "along the bottom mean Ctrl."),
            card("echo", "Echo", "Prints text to the screen.",
                 syn='echo "<text>"', demo='echo "Hello"', o="Hello"),
            card(">", "Redirect (overwrite)",
                 "Sends output into a file, replacing everything already in it.",
                 syn="<command> > <file>", demo='echo "text" > file.txt',
                 warn="> silently destroys the previous contents of the file."),
            card(">>", "Redirect (append)",
                 "Sends output into a file, adding to the end and keeping what's there.",
                 syn="<command> >> <file>", demo='echo "more" >> file.txt',
                 tip="One > overwrites, two >> append. Mixing these up is a classic "
                     "way to lose a file's contents."),
        ],
        "recap": "cat dumps, less pages, head/tail take the ends, tail -f watches live, "
                 "nano edits. > overwrites and >> appends.",
    },
    {
        "id": 4, "title": "System Information",
        "sub": "Read the machine's vital signs.",
        "intro": "When something is wrong — or you just landed on an unfamiliar box — "
                 "these commands tell you who and where you are, and how the hardware "
                 "is holding up.",
        "cards": [
            card("whoami", "Who am I", "Prints the username you are currently acting as.",
                 syn="whoami", demo="whoami", o=USER,
                 tip="Especially worth running after `sudo su` — it tells you whether "
                     "you're about to act as root."),
            card("hostname", "Hostname", "Prints the computer's name.",
                 syn="hostname", demo="hostname", o="debian"),
            card("uname -a", "Unix Name — all",
                 "Prints full kernel and system information.",
                 syn="uname -a", demo="uname -a",
                 o="Linux debian 6.12.94+deb13-amd64 #1 SMP PREEMPT_DYNAMIC x86_64"),
            card("uptime", "Uptime",
                 "Shows how long the system has been running, plus load average.",
                 syn="uptime", demo="uptime",
                 o=" 13:06:12 up 4 days,  2:11,  1 user,  load average: 0.42, 0.51, 0.48"),
            card("date", "Date", "Shows the current date and time.",
                 syn="date", demo="date", o="Thu 13 Aug 2026 13:06:12 AEST"),
            card("df -h", "Disk Free — human",
                 "Shows disk space per filesystem.",
                 syn="df -h", demo="df -h",
                 o="Filesystem      Size  Used Avail Use% Mounted on\n"
                   "/dev/nvme0n1p2  453G   91G  339G  22% /",
                 tip="-h means human-readable (G/M rather than raw blocks). Many "
                     "commands use -h for exactly this."),
            card("du -sh", "Disk Usage — summary, human",
                 "Shows the total size of one directory.",
                 syn="du -sh <directory>", demo="du -sh ~/Documents", o="1.4G\t/home/" + USER + "/Documents",
                 tip="df = free space on the whole disk. du = space used by a folder. "
                     "Easy to confuse: df is the disk, du is the directory."),
            card("free -h", "Free — human", "Shows RAM and swap usage.",
                 syn="free -h", demo="free -h",
                 o="               total   used   free  available\n"
                   "Mem:            15Gi   4.4Gi  6.8Gi      9.6Gi\n"
                   "Swap:           15Gi   2.5Gi   12Gi",
                 tip="Look at 'available', not 'free'. Linux deliberately uses spare RAM "
                     "as cache and hands it back instantly when a program needs it."),
            card("top", "Top", "Live view of running processes and resource usage.",
                 syn="top", demo="top", tip="Press q to quit."),
            card("htop", "Htop",
                 "A friendlier, colourful interactive version of top.",
                 syn="htop", demo="htop",
                 tip="Not installed by default — sudo apt install htop."),
            card("lscpu", "List CPU", "Shows CPU model, cores and threads.",
                 syn="lscpu", demo="lscpu",
                 o="Model name: AMD Ryzen 9 5900HX with Radeon Graphics\nCPU(s): 16"),
            card("lsblk", "List Block devices",
                 "Lists storage devices and their partitions as a tree.",
                 syn="lsblk", demo="lsblk",
                 o="NAME        SIZE MOUNTPOINT\nnvme0n1   476.9G\n└─nvme0n1p2 460.6G /"),
        ],
        "recap": "whoami/hostname/uname identify the box. uptime/date time it. "
                 "df/du/free measure space and memory. top/htop watch it live.",
    },
    {
        "id": 5, "title": "Users & Permissions",
        "sub": "Who may read, write and rule.",
        "intro": "Linux is multi-user. Every file has an owner, a group, and three sets "
                 "of permissions. Reading them is the skill that makes 'Permission "
                 "denied' stop being mysterious.",
        "cards": [
            card("ls -la", "Reading the permission string",
                 "The first column of ls -la encodes type and permissions.",
                 syn="ls -la", demo="ls -la",
                 o="-rw-r--r--  1 %s %s  1234 Jun 24 10:00 day1.txt\n"
                   "drwxr-xr-x  2 %s %s  4096 Jun 24 10:00 scripts" % (USER, USER, USER, USER),
                 tip="Read -rw-r--r-- in four chunks: [-] type (d = directory), "
                     "[rw-] owner, [r--] group, [r--] everyone else. "
                     "r = read, w = write, x = execute."),
            card("chmod", "Change Mode", "Changes a file's permissions.",
                 syn="chmod <mode> <file>", demo="chmod 644 file.txt",
                 tip="The numbers are r=4, w=2, x=1, added per chunk. 644 = owner 6 "
                     "(4+2 = read+write), group 4 (read), others 4 (read). "
                     "755 = owner rwx, everyone else r-x."),
            card("chmod +x", "Change Mode — executable",
                 "Marks a file as executable, which a script needs before it can run.",
                 syn="chmod +x <file>", demo="chmod +x script.sh",
                 tip="This is why a freshly written .sh gives 'Permission denied' — it "
                     "isn't broken, it just isn't executable yet."),
            card("chown", "Change Owner", "Changes which user owns a file.",
                 syn="chown <user> <file>", demo=f"chown {USER} file.txt",
                 tip="Usually needs sudo, since giving away or taking ownership is "
                     "a privileged act."),
            card("sudo", "Superuser Do",
                 "Runs a single command with administrator privileges.",
                 syn="sudo <command>", demo="sudo apt update",
                 warn="Never sudo a command you don't understand. Use it when Linux "
                      "says 'Permission denied' AND you know the action is safe."),
            card("su", "Switch User", "Switches to another user account entirely.",
                 syn="su <user>", demo="su root",
                 tip="sudo runs one command as root; su becomes another user until you "
                     "type exit."),
            card("passwd", "Password", "Changes your password.",
                 syn="passwd", demo="passwd"),
            card("groups", "Groups", "Shows which groups your user belongs to.",
                 syn="groups", demo="groups",
                 o=f"{USER} cdrom floppy sudo audio dip video plugdev users",
                 tip="Group membership is how you get access to things like disks or "
                     "docker without being root."),
            card("id", "Identity", "Shows your numeric user ID and all group IDs.",
                 syn="id", demo="id",
                 o=f"uid=1000({USER}) gid=1000({USER}) groups=1000({USER}),27(sudo)"),
        ],
        "recap": "ls -la shows owner/group/other permissions. chmod changes them "
                 "(644 files, 755 or +x for scripts), chown changes the owner, "
                 "sudo borrows root for one command.",
    },
    {
        "id": 6, "title": "Process Management",
        "sub": "Tame and slay running programs.",
        "intro": "Every running program is a process with a numeric PID. These commands "
                 "let you find them, watch them, pause them and kill them.",
        "cards": [
            card("ps aux", "Process Status — all users, extended",
                 "Lists every running process with details.",
                 syn="ps aux", demo="ps aux",
                 o="USER   PID %CPU %MEM COMMAND\n" + USER + "  9791  0.1  0.2 bash"),
            card("ps aux | grep", "Find one process",
                 "Filters the full process list down to what you're looking for.",
                 syn="ps aux | grep <name>", demo="ps aux | grep firefox",
                 tip="Your own grep usually appears in the results — that's normal, "
                     "not a second copy of the program."),
            card("top", "Top", "Live, continuously updating process list.",
                 syn="top", demo="top", tip="Press q to quit. Shift+M sorts by memory."),
            card("kill", "Kill", "Asks a process to shut down, by PID.",
                 syn="kill <PID>", demo="kill 1234",
                 tip="This sends a polite signal (TERM) that lets the program save and "
                     "clean up. Always try this before -9."),
            card("kill -9", "Kill — force",
                 "Forcibly terminates a process that won't stop.",
                 syn="kill -9 <PID>", demo="kill -9 1234",
                 warn="The program gets no chance to save or clean up. Last resort."),
            card("pkill", "Process Kill", "Kills processes by name rather than PID.",
                 syn="pkill <name>", demo="pkill firefox",
                 warn="Matches broadly — pkill on a common word can kill more than you "
                      "meant, including your own terminal. Check with pgrep first."),
            card("jobs", "Jobs", "Lists background jobs started from this terminal.",
                 syn="jobs", demo="jobs", o="[1]+  Running    sleep 30 &"),
            card("bg", "Background", "Resumes a paused job in the background.",
                 syn="bg %<job>", demo="bg %1"),
            card("fg", "Foreground", "Brings a background job back to the foreground.",
                 syn="fg %<job>", demo="fg %1"),
            card("&", "Ampersand", "Runs a command in the background immediately.",
                 syn="<command> &", demo="sleep 60 &", o="[1] 10042",
                 tip="It prints the job number and the PID."),
            card("Ctrl+C", "Interrupt", "Stops the command currently running.",
                 syn="(keyboard)", tip="Not typed as a command — hold Ctrl and press C."),
            card("Ctrl+Z", "Suspend", "Pauses the current command and returns your prompt.",
                 syn="(keyboard)",
                 tip="The job is paused, not killed. Resume it with fg, or push it to "
                     "the background with bg."),
        ],
        "recap": "ps aux finds processes, top watches them, kill/pkill stop them "
                 "(try plain kill before -9). & backgrounds, Ctrl+Z pauses, fg/bg move "
                 "jobs between foreground and background.",
    },
    {
        "id": 7, "title": "Networking", "sub": "Reach across the wire.",
        "intro": "Check your own address, test whether you can reach something, and "
                 "move files between machines.",
        "cards": [
            card("ip a", "IP Address",
                 "Shows all network interfaces and their IP addresses.",
                 syn="ip a", demo="ip a",
                 o="2: wlan0: <BROADCAST,MULTICAST,UP> mtu 1500\n"
                   "    inet 192.168.1.42/24 brd 192.168.1.255 scope global wlan0",
                 tip="Replaces the older ifconfig, which is no longer installed by "
                     "default on Debian."),
            card("ping", "Ping", "Tests whether you can reach a host, and how fast.",
                 syn="ping <host>", demo="ping google.com",
                 tip="Runs forever until you press Ctrl+C."),
            card("ping -c 4", "Ping — count",
                 "Sends exactly N packets, then stops on its own.",
                 syn="ping -c <n> <host>", demo="ping -c 4 google.com",
                 o="64 bytes from 142.250.70.206: icmp_seq=1 ttl=116 time=12.3 ms\n"
                   "4 packets transmitted, 4 received, 0% packet loss",
                 tip="A failed ping does NOT always mean the host is down — many "
                     "machines and firewalls simply ignore ICMP."),
            card("curl", "Client URL",
                 "Transfers data from a URL — fetch pages, call APIs.",
                 syn="curl <url>", demo="curl https://example.com"),
            card("wget", "Web Get", "Downloads a file from the internet to disk.",
                 syn="wget <url>", demo="wget https://example.com/file.zip",
                 tip="curl prints to the screen by default; wget saves to a file by "
                     "default. That's the practical difference."),
            card("ss -tuln", "Socket Statistics",
                 "Shows open ports and which services are listening.",
                 syn="ss -tuln", demo="ss -tuln",
                 o="Netid State  Local Address:Port\ntcp   LISTEN 0.0.0.0:22",
                 tip="-t TCP, -u UDP, -l listening only, -n numeric (don't resolve "
                     "names). Replaces the old netstat."),
            card("traceroute", "Trace Route",
                 "Shows every hop along the network path to a host.",
                 syn="traceroute <host>", demo="traceroute google.com",
                 tip="Useful for finding WHERE a connection dies, not just that it did."),
            card("nslookup", "Name Server Lookup",
                 "Looks up the DNS records for a domain.",
                 syn="nslookup <domain>", demo="nslookup google.com",
                 tip="If ping fails but nslookup works, the network is fine and DNS "
                     "isn't the problem — and vice versa."),
            card("ssh", "Secure Shell",
                 "Opens a secure terminal session on a remote machine.",
                 syn="ssh <user>@<host>", demo="ssh user@192.168.1.10"),
            card("scp", "Secure Copy",
                 "Copies files to or from a remote machine over SSH.",
                 syn="scp <file> <user>@<host>:<path>",
                 demo="scp file.txt user@host:~/",
                 tip="Same source-then-destination order as cp. Add -r for directories."),
        ],
        "recap": "ip a shows your address, ping/traceroute test reachability, "
                 "nslookup checks DNS, ss shows listening ports, ssh/scp reach "
                 "other machines.",
    },
    {
        "id": 8, "title": "Package Management",
        "sub": "Install, update and purge software.",
        "intro": "You don't download installers on Linux. A package manager fetches "
                 "software from trusted repositories and handles dependencies for you. "
                 "On Debian that's apt; snap is a second, universal system.",
        "cards": [
            card("sudo apt update", "Update the package list",
                 "Refreshes the list of available packages and versions.",
                 syn="sudo apt update", demo="sudo apt update",
                 tip="This does NOT install anything — it only refreshes the catalogue. "
                     "Always run it before installing."),
            card("sudo apt upgrade", "Upgrade installed packages",
                 "Installs available updates for everything already installed.",
                 syn="sudo apt upgrade", demo="sudo apt upgrade"),
            card("sudo apt install", "Install a package",
                 "Downloads and installs a package and its dependencies.",
                 syn="sudo apt install <package>", demo="sudo apt install vlc"),
            card("sudo apt remove", "Remove a package",
                 "Uninstalls a package but keeps its configuration files.",
                 syn="sudo apt remove <package>", demo="sudo apt remove vlc",
                 tip="Use `purge` instead of `remove` if you also want the config gone."),
            card("sudo apt autoremove", "Autoremove",
                 "Removes leftover dependencies nothing needs any more.",
                 syn="sudo apt autoremove", demo="sudo apt autoremove"),
            card("apt search", "Search for a package",
                 "Searches the repositories by name or keyword.",
                 syn="apt search <term>", demo="apt search music player",
                 tip="No sudo needed — searching changes nothing."),
            card("apt show", "Show package details",
                 "Prints the description, version, size and dependencies.",
                 syn="apt show <package>", demo="apt show libreoffice"),
            card("dpkg -l", "Debian Package — list",
                 "Lists every installed package.",
                 syn="dpkg -l", demo="dpkg -l",
                 tip="dpkg is the low-level tool apt is built on. Pipe it to grep to "
                     "check whether one thing is installed: dpkg -l | grep vlc"),
            card("snap install", "Snap install",
                 "Installs a snap — a self-contained, universal package.",
                 syn="snap install <package>", demo="snap install vlc",
                 tip="Snaps bundle their dependencies, so they're bigger but work on "
                     "any distro. Obsidian on this laptop is a snap."),
            card("snap list", "Snap list", "Lists installed snaps.",
                 syn="snap list", demo="snap list"),
        ],
        "recap": "apt update refreshes the catalogue, apt install/remove manage "
                 "software, apt search/show explore it. Snap is the parallel universal "
                 "system. Anything that changes the system needs sudo.",
    },
    {
        "id": 9, "title": "Searching & Filtering",
        "sub": "Find anything, filter everything.",
        "intro": "This is the most powerful section in the lab. The pipe | sends one "
                 "command's output into the next, letting you build a custom tool out "
                 "of small pieces. find locates files; grep looks inside them.",
        "cards": [
            card("find", "Find", "Searches a directory tree for files by name.",
                 syn='find <path> -name "<pattern>"', demo='find ~ -name "*.txt"',
                 o=f"/home/{USER}/LinuxLab/notes/day1.txt",
                 tip="Quote the pattern so the shell doesn't expand * before find "
                     "sees it."),
            card("find -type f", "Find — files only",
                 "Restricts the search to regular files.",
                 syn='find <path> -type f -name "<pattern>"',
                 demo='find . -type f -name "*.log"'),
            card("find -type d", "Find — directories only",
                 "Restricts the search to directories.",
                 syn="find <path> -type d", demo="find . -type d"),
            card("grep", "Global Regular Expression Print",
                 "Searches for text INSIDE files.",
                 syn='grep "<text>" <file>', demo='grep "error" logfile.txt',
                 tip="find looks for file NAMES. grep looks at file CONTENTS. That "
                     "distinction is the whole point."),
            card("grep -r", "Grep — recursive",
                 "Searches inside every file in a directory tree.",
                 syn='grep -r "<text>" <directory>', demo='grep -r "password" ~/'),
            card("grep -i", "Grep — case-insensitive",
                 "Ignores upper/lower case when matching.",
                 syn='grep -i "<text>" <file>', demo='grep -i "hello" file.txt'),
            card("grep -n", "Grep — line numbers",
                 "Shows the line number of each match.",
                 syn='grep -n "<text>" <file>', demo='grep -n "error" file.txt',
                 tip="Flags stack: grep -rin searches recursively, case-insensitively, "
                     "with line numbers."),
            card("|", "Pipe",
                 "Sends the output of one command straight into another.",
                 syn="<command> | <command>", demo='ls -la | grep ".txt"',
                 tip="The central idea of the Unix shell: lots of small tools, chained. "
                     "Read left to right, like a production line."),
            card("wc -l", "Word Count — lines",
                 "Counts lines. Most often used at the end of a pipe.",
                 syn="wc -l <file>", demo="cat file.txt | wc -l", o="42",
                 tip="'How many?' questions almost always end in | wc -l."),
            card("sort", "Sort", "Sorts lines alphabetically or numerically.",
                 syn="sort <file>", demo="cat names.txt | sort"),
            card("uniq", "Unique", "Removes ADJACENT duplicate lines.",
                 syn="uniq", demo="sort names.txt | uniq",
                 tip="uniq only spots duplicates that sit next to each other, which is "
                     "why it is nearly always used after sort."),
            card("cut", "Cut", "Extracts specific columns from each line.",
                 syn="cut -d<delim> -f<field>", demo="cut -d: -f1 /etc/passwd",
                 tip="-d sets the delimiter, -f picks the field. Here: split on ':' "
                     "and take field 1 — the usernames."),
        ],
        "recap": "find locates files by name, grep searches inside them, and | chains "
                 "commands together. sort | uniq | wc -l is the classic combination for "
                 "counting distinct things.",
    },
    {
        "id": 10, "title": "Getting Help",
        "sub": "You never memorise everything. You look it up.",
        "intro": "Nobody remembers every flag. The difference between a beginner and an "
                 "experienced user is not memory — it's knowing how to find the answer "
                 "in ten seconds without leaving the terminal.",
        "cards": [
            card("man", "Manual", "Opens the full manual page for a command.",
                 syn="man <command>", demo="man ls",
                 o="LS(1)                 User Commands                LS(1)\n\n"
                   "NAME\n       ls - list directory contents\n\n"
                   "SYNOPSIS\n       ls [OPTION]... [FILE]...",
                 tip="Arrow keys scroll, / searches, q quits — the same keys as less, "
                     "because man uses less to display."),
            card("--help", "Help flag",
                 "Prints a quick summary of a command's options.",
                 syn="<command> --help", demo="ls --help",
                 tip="Faster than man when you just need to remember one flag."),
            card("info", "Info", "Shows fuller documentation for some GNU commands.",
                 syn="info <command>", demo="info coreutils"),
            card("whatis", "What is",
                 "Prints a one-line description of a command.",
                 syn="whatis <command>", demo="whatis grep",
                 o="grep (1) - print lines that match patterns"),
            card("apropos", "Apropos",
                 "Searches the manual pages by keyword — for when you don't know the "
                 "command's name yet.",
                 syn="apropos <keyword>", demo="apropos network",
                 tip="The answer to 'I know what I want to do but not what it's called'."),
            card("type", "Type",
                 "Tells you what a name actually is — program, alias, builtin or function.",
                 syn="type <command>", demo="type ls",
                 o="ls is aliased to `ls --color=auto'"),
            card("which", "Which",
                 "Shows the full path of the program that would run.",
                 syn="which <command>", demo="which python3", o="/usr/bin/python3",
                 tip="Vital when two versions are installed and you need to know which "
                     "one you're actually getting."),
        ],
        "recap": "man for the full reference, --help for a quick reminder, whatis for a "
                 "one-liner, apropos to search by topic, type/which to find out what a "
                 "command really is and where it lives.",
    },
    {
        "id": 11, "title": "Putting It Together",
        "sub": "How the Final Trials are built.",
        "intro": "The Final Trials chain these commands into real tasks, exactly like "
                 "the guided exercises at the end of the lab. Nothing new is introduced "
                 "— what changes is that you now decide WHICH command to use, and in "
                 "what order.",
        "cards": [
            card("Exercise 1", "Explore your system",
                 "Identify the machine and its state: who you are, the hostname, the "
                 "kernel, uptime, disk and memory.",
                 syn="whoami · hostname · uname -a · uptime · df -h · free -h",
                 tip="A pattern worth keeping: this is the first thing to run on any "
                     "unfamiliar machine."),
            card("Exercise 2", "Build a folder structure",
                 "Create a nested project tree, add files, copy and rename them.",
                 syn="mkdir -p · touch · cp · mv · ls",
                 tip="mkdir -p first, then touch the files, then verify with ls before "
                     "moving on."),
            card("Exercise 3", "Find and search",
                 "Locate files by name, then search inside them for text.",
                 syn='find ~ -name "*.txt" · grep -r "word" ~/dir · | wc -l',
                 tip="find for names, grep for contents, pipe to combine."),
            card("Exercise 4", "Monitor your system",
                 "Inspect running processes, resource usage and background jobs.",
                 syn="ps aux | grep · top · free -h · sleep 60 & · jobs · kill",
                 tip="Find the PID first, then act on it. Never guess a PID."),
            card("Exercise 5", "Permissions challenge",
                 "Create a script, make it executable, inspect and change ownership.",
                 syn="nano · chmod +x · ls -la · chown · sudo",
                 tip="chmod +x is the step people forget — a script that won't run is "
                     "usually just not executable yet."),
        ],
        "recap": "Every trial is a chain of things you already know. Work out the goal, "
                 "pick the tool for each step, and check the result before continuing.",
    },
]


def _cmd_matches(expected, typed):
    """Forgiving compare for the follow-along step (bash is case-sensitive)."""
    return " ".join(typed.split()) == " ".join(expected.split())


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
        print(C.GREY + "    example  " + C.RESET + C.GREEN + "$ " + cd["demo"] + C.RESET)
    if cd.get("o"):
        print(C.GREY + "  ┌─ output " + "─" * 47 + C.RESET)
        for ln in cd["o"].split("\n"):
            print(C.GREY + "  │ " + C.RESET + C.WHITE + ln + C.RESET)
        print(C.GREY + "  └" + "─" * 57 + C.RESET)
    if cd.get("tip"):
        print(C.YELLOW + _para("💡 " + cd["tip"], "  ", "     ") + C.RESET)
    if cd.get("warn"):
        print(C.RED + _para("⚠  " + cd["warn"], "  ", "     ") + C.RESET)

    # follow-along: type it once. No score, no fail — this is a class, not a test.
    if not cd.get("demo"):
        return ask(C.GREY + "\n  press Enter for the next command…" + C.RESET)

    print(C.DIM + "\n  Type it yourself to lock it in "
          + C.RESET + C.GREY + "(Enter to skip · 'next' to move on · 'quit' to leave)"
          + C.RESET)
    while True:
        raw = ask(C.CYAN + f"  {USER}@class" + C.MAGENTA + "$ " + C.RESET)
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
            print(C.YELLOW + "\n  Lesson bookmarked. Come back anytime. 🐧" + C.RESET)
            save_progress(p)
            return "quit"

    # mark studied (kept separate from challenge progress)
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
        print(C.CYAN + _para("You're ready for Level %d: %s."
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
              + C.GREY + "(learn the commands first, then take the challenge)\n"
              + C.RESET)
        lessons = p.get("lessons", {})
        for ls in LESSONS:
            rec = lessons.get(str(ls["id"]), {})
            mark = (C.GREEN + "✔ studied" + C.RESET) if rec.get("studied") \
                else (C.GREY + "· new ·" + C.RESET)
            num = C.CYAN + f"{ls['id']:>2}" + C.RESET
            name = C.WHITE + ls["title"] + C.RESET
            cnt = C.GREY + f"{len(ls['cards']):>2} cmds" + C.RESET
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


# --------------------------------------------------------------------------- #
#  Menus                                                                        #
# --------------------------------------------------------------------------- #
def level_select(p):
    while True:
        clear()
        banner()
        print(C.BOLD + "  Select a level  " + C.RESET
              + C.GREY + "(replay any unlocked level as often as you like)\n"
              + C.RESET)
        for l in ALL_LEVELS:
            rec = p["levels"].get(str(l["id"]), {})
            unlocked = is_unlocked(p, l["id"])
            stars = rec.get("stars", 0)
            if unlocked:
                star_str = C.YELLOW + "★" * stars + C.GREY + "☆" * (3 - stars) \
                    + C.RESET
                num = C.GREEN + f"{l['id']:>2}" + C.RESET
                name = C.WHITE + l["title"] + C.RESET
            else:
                star_str = C.GREY + "· locked ·" + C.RESET
                num = C.GREY + f"{l['id']:>2}" + C.RESET
                name = C.GREY + l["title"] + C.RESET
            tag = C.MAGENTA + "  [FINAL]" + C.RESET if l["id"] == 11 else ""
            print(f"   {num}  {name:<34} {star_str}{tag}")
        print(C.GREY + "\n   b) back" + C.RESET)
        choice = ask(C.CYAN + "\n  choose a level number: " + C.RESET).strip().lower()
        if choice in ("b", "back", "quit", ""):
            return
        if not choice.isdigit():
            continue
        lid = int(choice)
        target = next((l for l in ALL_LEVELS if l["id"] == lid), None)
        if not target:
            continue
        if not is_unlocked(p, lid):
            print(C.RED + f"  Level {lid} is locked — clear level {lid - 1} first."
                  + C.RESET)
            ask(C.GREY + "  press Enter…" + C.RESET)
            continue
        play_level(target, p)


def how_to_play():
    clear()
    banner()
    print(C.BOLD + "  How to play\n" + C.RESET)
    lines = [
        ("The game gives you a scenario. You type the Linux command that solves "
         "it, then press Enter."),
        "",
        (C.GREEN + "Nothing you type is executed" + C.RESET
         + " — it's checked, not run. Practising `rm -rf` here is completely safe."),
        "",
        "At any prompt you can type:",
        f"   {C.YELLOW}hint{C.RESET}  — a nudge and the first word (still scores if you get it)",
        f"   {C.YELLOW}skip{C.RESET}  — reveal the answer and move on (no XP)",
        f"   {C.YELLOW}quit{C.RESET}  — save and leave",
        "",
        ("Flags are order-independent: " + C.CYAN + "ls -la" + C.RESET + " and "
         + C.CYAN + "ls -al" + C.RESET + " both pass. First-try answers score most."),
        "",
        ("Clear a level (1★+) to unlock the next. Every unlocked level is "
         "replayable forever, and " + C.MAGENTA + "Endless Practice" + C.RESET
         + " reshuffles drills from all of them — that's how the commands stick."),
    ]
    for ln in lines:
        print(wrap("  " + ln) if ln else "")
    ask(C.GREY + "\n  press Enter to return…" + C.RESET)


def main_menu():
    p = load_progress()
    while True:
        clear()
        banner()
        done = completed_count(p)
        print("  Adventurer: " + C.GREEN + C.BOLD + USER + C.RESET
              + "    Rank: " + C.MAGENTA + C.BOLD + rank_for(done) + C.RESET
              + f"    XP: {C.BOLD}{p.get('total_xp', 0)}{C.RESET}"
              + f"    Levels cleared: {C.BOLD}{done}/{len(ALL_LEVELS)}{C.RESET}")
        print(C.GREY + "  " + "─" * 58 + C.RESET)
        # next level for campaign
        nxt = next((l for l in ALL_LEVELS if not
                    p["levels"].get(str(l["id"]), {}).get("stars", 0)
                    and is_unlocked(p, l["id"])), None)
        camp = (f"Continue campaign  →  Level {nxt['id']}: {nxt['title']}"
                if nxt else "Campaign complete — replay or go Endless")
        studied = len([1 for v in p.get("lessons", {}).values()
                       if v.get("studied")])
        print(f"   {C.BLUE}c{C.RESET}) 📖 Classroom  "
              + C.GREY + f"(guided walkthrough — {studied}/{len(LESSONS)} studied)"
              + C.RESET)
        print(f"   {C.CYAN}1{C.RESET}) {camp}")
        print(f"   {C.CYAN}2{C.RESET}) Select / replay a level")
        print(f"   {C.CYAN}3{C.RESET}) Endless practice  {C.GREY}(random drills){C.RESET}")
        print(f"   {C.CYAN}4{C.RESET}) How to play")
        print(f"   {C.CYAN}5{C.RESET}) Reset progress")
        print(f"   {C.CYAN}6{C.RESET}) Quit")
        choice = ask(C.CYAN + "\n  > " + C.RESET).strip().lower()

        if choice in ("c", "class", "classroom"):
            classroom(p)
        elif choice == "1":
            if nxt:
                play_level(nxt, p)
            else:
                endless_mode(p)
        elif choice == "2":
            level_select(p)
        elif choice == "3":
            endless_mode(p)
        elif choice == "4":
            how_to_play()
        elif choice == "5":
            if ask(C.RED + "  Really wipe all progress? (y/N) "
                   + C.RESET).strip().lower() == "y":
                p = {"levels": {}, "total_xp": 0, "lessons": {}}
                save_progress(p)
        elif choice in ("6", "quit", "q", "exit"):
            print(C.GREEN + "\n  Keep practising, " + USER
                  + ". The shell rewards the persistent. 🐧\n" + C.RESET)
            return


# --------------------------------------------------------------------------- #
#  Self-test: every canonical answer must pass its own validator.              #
# --------------------------------------------------------------------------- #
def selftest():
    fails = 0
    total = 0
    for lv in ALL_LEVELS:
        for e in lv["ex"]:
            total += 1
            if not check(e, e["sol"]):
                fails += 1
                print(f"FAIL  L{lv['id']}  {e['sol']!r}  ({e['s'][:50]}...)")
    print(f"\nself-test: {total - fails}/{total} solutions validate "
          f"({'ALL PASS' if fails == 0 else str(fails) + ' FAILED'})")

    # Classroom gate: every lesson must pair with a level, carry content, and
    # every follow-along demo must satisfy its own comparison.
    lfails = 0
    lcards = 0
    level_ids = {l["id"] for l in ALL_LEVELS}
    for ls in LESSONS:
        if ls["id"] not in level_ids:
            lfails += 1
            print(f"FAIL  class {ls['id']} has no matching level")
        for key in ("title", "sub", "intro", "recap", "cards"):
            if not ls.get(key):
                lfails += 1
                print(f"FAIL  class {ls['id']} missing {key!r}")
        for cd in ls["cards"]:
            lcards += 1
            if not (cd.get("c") and cd.get("n") and cd.get("w")):
                lfails += 1
                print(f"FAIL  class {ls['id']} card {cd.get('c')!r} incomplete")
            if cd.get("demo") and not _cmd_matches(cd["demo"], cd["demo"]):
                lfails += 1
                print(f"FAIL  class {ls['id']} demo {cd['demo']!r} fails its own check")
    covered = {ls["id"] for ls in LESSONS}
    missing = sorted(level_ids - covered)
    if missing:
        lfails += 1
        print(f"FAIL  levels with no class: {missing}")
    print(f"classroom: {len(LESSONS)} classes / {lcards} command cards "
          f"({'ALL PASS' if lfails == 0 else str(lfails) + ' FAILED'})")
    return 0 if (fails == 0 and lfails == 0) else 1


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    try:
        main_menu()
    except KeyboardInterrupt:
        print("\n" + C.GREEN + "  Saved. See you next time. 🐧" + C.RESET)
