# Privacy Notice

**Short version: these games collect nothing, send nothing, and phone home to
nobody. Everything stays on your machine.**

Last updated: 2026-08-13

---

## What is collected

**Nothing is collected by the authors.** There is no analytics, no telemetry, no
crash reporting, no usage tracking, and no account of any kind. Neither game
contacts a server, because neither game contains any networking code at all.

You can verify this yourself — each game is a single readable Python file:

```bash
grep -nE "socket|urllib|requests|http|subprocess|eval|exec" command-quest/command_quest.py
grep -nE "socket|urllib|requests|http|subprocess|eval|exec" powershell-quest/powershell_quest.py
```

Neither file imports a networking library. The only modules used are from the
Python standard library: `getpass`, `json`, `os`, `random`, `re`, `sys`,
`textwrap` and `pathlib`.

---

## What is stored on your computer

One small JSON file per game, holding your XP, stars, which levels you have
cleared and which classes you have studied:

| Game | File |
|---|---|
| 🐧 Command Quest | `~/.local/share/command-quest/progress.json` |
| ⚡ PowerShell Quest | `~/.local/share/powershell-quest/progress.json` |

On Windows, `~` is your user profile folder (`C:\Users\<you>`).

It looks like this — no personal data beyond your scores:

```json
{
  "levels": { "1": { "stars": 3, "best_xp": 70 } },
  "total_xp": 194,
  "lessons": { "1": { "studied": true, "times": 1 } }
}
```

**To delete it:** choose *Reset progress* in the menu, or simply delete the file.
Nothing else is left behind. Uninstalling means deleting the folder you cloned.

---

## What is read from your computer

Your **username only**, read at runtime via Python's `getpass.getuser()`. It is
used purely to personalise the on-screen prompt and example output, so the game
says `you@quest$` with your name rather than a stranger's.

It is **never stored** in the progress file and **never transmitted anywhere** —
it exists only in memory while the game is running.

Nothing else about your system is read. The games do not scan your files, list
your directories, inspect your processes, or look at your network.

---

## What the games never do

- ❌ Execute anything you type — answers are compared as **text**, never run
- ❌ Read, modify or delete any of your files (other than their own progress file)
- ❌ Make any network request
- ❌ Install anything, or require any dependency beyond Python itself
- ❌ Require an account, a licence key, or an internet connection

The commands shown in the games are **simulated**. When a lesson displays the
output of `ls -la` or `Get-Process`, that text is a fixed example baked into the
file — the real command is never invoked.

---

## Children and general audiences

The games contain no user-generated content, no chat, no online component and no
advertising. There is nothing to moderate and no way for one player to reach
another.

---

## Changes to this notice

If the behaviour ever changes, this file changes with it in the same commit.
Because the whole program is two readable files, you never have to take this
notice on trust — you can check.

---

## Questions

Open an issue on the repository.
