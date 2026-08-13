# ⚡ PowerShell Quest — a Windows PowerShell practice game

A gamified, replayable terminal trainer built from your **Windows PowerShell Lab**.
It gives you a scenario, you type the cmdlet that solves it, and it checks your
answer with feedback + simulated output. **Nothing you type is ever executed** —
it's a recall game, so practising `Remove-Item -Recurse -Force` here deletes
absolutely nothing.

The companion to 🐧 **Command Quest** — same game, same theme, other platform.

Pure Python 3, **standard library only** — no `pip install`, no dependencies.
**You do not need Windows to play it.** It runs fine on your Debian laptop; it's
a memory game about PowerShell, not a PowerShell interpreter.

## Run it

```bash
cd powershell-quest
./powershell_quest.py
# or
./play
```

If `./powershell_quest.py` complains about permissions:

```bash
python3 powershell_quest.py
```

## Two modes: learn it, then prove it

**📖 Classroom** (menu option `c`) is the guided walkthrough — a class, not a test.
It teaches every cmdlet the way the lab document does, one card at a time:

- what the cmdlet is and what it does, with its syntax
- a worked example with realistic output
- the 💡 tips and ⚠ warnings that matter (`Format-*` must come last,
  `Remove-Item` has no Recycle Bin, `-Force` suppresses the prompt, …)
- then you type it once yourself to lock it in — **no score, no fail state**,
  Enter skips, and it shows you the answer if you get it wrong

Finish a class and it offers to drop you straight into the matching zone.
Classes are never locked — read ahead whenever you like.

**⚔ The challenge** is the original recall game, completely unchanged.

## What's inside

- **14 classes / 152 cmdlet cards** — one per zone, plus a standalone
  **Active Directory** class (see below).
- **12 cmdlet zones**, one per section of the lab, with a short scenario for
  every command (Get-Location → Pop-Location, New-Item → Test-Path,
  Get-Content → Out-File, Get-Process → Restart-Service, Test-Connection →
  tracert, winget/choco, Where-Object/Select-String, variables & `.ps1`,
  Get-Help/Get-Member …).
- **The Final Trials** — the five guided exercises from Section 13, chained
  into multi-step challenges you tackle after the drills.
- **143 scenarios** total.
- **XP, ranks, and 1–3 stars** per zone. First-try answers score most.
- **Unlock as you go**, but every cleared zone stays replayable forever.
- **Endless Practice** — reshuffles drills from every zone you've unlocked.

### The zones

| # | Zone | Rank earned | Lab section |
|---|---|---|---|
| 1 | The Verb-Noun Gate | Prompt Initiate | 1 — Introduction & aliases |
| 2 | The Wayfinder's Drive | Path Seeker | 2 — Navigation |
| 3 | The Item Forge | Item Smith | 3 — Files & directories |
| 4 | The Hall of Contents | Content Reader | 4 — Viewing & editing |
| 5 | The Machine Oracle | System Diviner | 5 — System information |
| 6 | The Warden's Ledger | ACL Warden | 6 — Users & permissions |
| 7 | The Process Hunt | Process Hunter | 7 — Processes & services |
| 8 | The Signal Tower | Net Ranger | 8 — Networking |
| 9 | The Package Bazaar | Package Broker | 9 — winget & Chocolatey |
| 10 | The Pipeline Labyrinth | Pipeline Adept | 10 — Searching & filtering |
| 11 | The Scriptwright's Study | Script Weaver | 11 — Variables & scripts |
| 12 | The Library of Verbs | Lore Keeper | 12 — Getting help |
| 13 | The Final Trials | **Shell Archmage** | 13 — Guided exercises |

### Class 14 — Active Directory (classroom only)

A standalone class that goes beyond the original lab, for anyone studying AD:
domains and forests, `Get-/New-/Set-ADUser`, groups and membership,
computer objects and OUs, promoting a DC with `Install-ADDSForest`, joining a
machine with `Add-Computer`, and diagnosing the join with
`Test-ComputerSecureChannel`, `nltest` and the `_ldap._tcp` SRV lookup.

It has no matching challenge zone — it's a reference class you can work through
at any time. Password examples deliberately use `(Read-Host -AsSecureString)`
and `Get-Credential`, never a plaintext password on the command line.

## Playing

At any prompt you can type:

- `hint` — a nudge and the first word (still scores if you then get it)
- `skip` — reveal the answer and move on
- `quit` — save and leave

Progress saves automatically to
`~/.local/share/powershell-quest/progress.json`.

## What counts as correct

This is where it differs from the Linux game, because PowerShell differs from
bash:

- **Cmdlets are case-insensitive**, exactly like the real shell —
  `get-childitem` == `Get-ChildItem` == `GET-CHILDITEM`. (Command Quest is
  case-*sensitive*, because bash is.)
- **Aliases are accepted** wherever the lab teaches them: `ls`, `dir` and `gci`
  all satisfy a Get-ChildItem question; `rm`, `del` and `ri` all satisfy
  Remove-Item.
- **Parameters may be abbreviated** if unambiguous, like the real shell:
  `-Rec` satisfies `-Recurse`.
- **Paths accept `\` or `/`**, and a trailing separator is ignored, so
  `oldstuff/` == `oldstuff`.

## Verify it after any edit

The self-test has two gates — a positive one and a negative one:

```bash
python3 powershell_quest.py --selftest
# -> self-test: 146/146 solutions validate (ALL PASS)
# -> anti-cheat: 146/146 checkers reject junk input (ALL PASS)
# -> classroom: 14 classes / 152 cmdlet cards (ALL PASS)
```

The third gate checks the classroom: every class has content, ids are unique,
each non-standalone class pairs with a zone, and every follow-along example
validates against its own comparison.

## Safe to share

One file, standard library only, and it is safe to hand to anyone:

- **nothing you type is ever executed** — answers are string-checked, never run
- no `eval`, `exec`, `subprocess`, sockets or network calls of any kind
- no telemetry, no downloads; it works entirely offline
- the only thing it writes is `~/.local/share/powershell-quest/progress.json`
- your username is read at runtime with `getpass`, so examples personalise
  themselves to whoever is playing — no machine details are baked in
- AD examples use a neutral `corp.local` and never show a plaintext password

The second gate matters: a positive-only test passes happily even if a
validator is so loose it accepts *anything*. The anti-cheat pass throws junk
("hello", empty input, unrelated cmdlets) at every checker and fails the build
if any of them accept it.

Add `--no-color` if you're piping output or your terminal doesn't do ANSI.

## Copy it to another machine

It's a single self-contained file — that one file *is* the whole game.

```bash
# over SSH
scp powershell_quest.py user@otherhost:~/
```

Or drop `powershell_quest.py` on a USB stick. No install, no dependencies.

On Windows itself, just run `python powershell_quest.py` in a PowerShell
window — which is a pleasingly recursive way to practise.
