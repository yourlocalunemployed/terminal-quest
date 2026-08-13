# 🐧 Command Quest — a Linux command-line practice game

A gamified, replayable terminal trainer built from your **Linux Command Line Lab**.
It gives you a scenario, you type the command that solves it, and it checks your
answer with feedback + simulated output. **Nothing you type is ever executed** —
it's a recall game, so practising `rm -rf` here deletes absolutely nothing.

Pure Python 3, **standard library only** — no `pip install`, no dependencies.
Runs on any Debian box, including your laptop.

## Run it

```bash
cd command-quest
./command_quest.py
# or
./play
```

If `./command_quest.py` complains about permissions:

```bash
python3 command_quest.py
```

## Two modes: learn it, then prove it

**📖 Classroom** (menu option `c`) is the guided walkthrough — a class, not a test.
It teaches every command the way the lab document does, one card at a time:

- what the command is and what its name stands for
- what it actually does, and its syntax
- a worked example with realistic output
- the 💡 tips and ⚠ warnings that matter (`rm` has no undo, `>` overwrites, …)
- then you type it once yourself to lock it in — **no score, no fail state**,
  Enter skips, and it shows you the answer if you get it wrong

Finish a class and it offers to drop you straight into the matching challenge
level. Classes are never locked — you can read ahead whenever you like.

**⚔ The challenge** is the original recall game, completely unchanged.

## What's inside

- **11 classes / 103 command cards**, one class per level, built from the same
  lab sections.
- **10 command levels**, one themed "zone" per section of the lab, with a short
  scenario for every command (pwd → cd, mkdir → rm, cat → nano, ps → kill,
  ping → scp, apt, grep/find/sort, man/which …).
- **The Final Trials** — the guided/"real lab" exercises from the doc, chained
  into multi-step challenges you tackle after the drills.
- **XP, ranks, and 1–3 stars** per level. First-try answers score most.
- **Unlock as you go**, but every cleared level stays replayable forever.
- **Endless Practice** — reshuffles drills from every level you've unlocked, so
  you can keep the commands in muscle memory long after finishing.

## Playing

At any command prompt you can type:

- `hint` — a nudge and the first word (still scores if you then get it)
- `skip` — reveal the answer and move on
- `quit` — save and leave

Flags are order-independent (`ls -la` == `ls -al`). Command names are
case-sensitive, like the real shell. Progress saves automatically to
`~/.local/share/command-quest/progress.json`.

## Copy it to another machine

It's a single self-contained file — that one file *is* the whole game.

```bash
# over SSH
scp command_quest.py user@otherhost:~/

# then on the other machine
python3 ~/command_quest.py
```

Or drop `command_quest.py` on a USB stick. No install, no dependencies, and it
runs on anything with Python 3.9+ — including a locked-down lab machine where you
can't install packages.

## Verify it after any edit

A built-in self-test confirms every level's own answer still validates, and that
the classroom content is complete and paired to a level:

```bash
python3 command_quest.py --selftest
# -> self-test: 105/105 solutions validate (ALL PASS)
# -> classroom: 11 classes / 103 command cards (ALL PASS)
```

## Safe to share

One file, standard library only, and it is safe to hand to anyone:

- **nothing you type is ever executed** — answers are string-checked, never run
- no `eval`, `exec`, `subprocess`, sockets or network calls of any kind
- no telemetry, no downloads; it works entirely offline
- the only thing it writes is `~/.local/share/command-quest/progress.json`
- your username is read at runtime with `getpass`, so examples personalise
  themselves to whoever is playing — no machine details are baked in

Add `--no-color` if you're piping output or your terminal doesn't do ANSI colours.
