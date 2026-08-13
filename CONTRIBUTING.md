# Contributing

Corrections and additions are welcome. The most valuable contribution is
**fixing a command that is explained wrongly** — see
[AI-DISCLOSURE.md](AI-DISCLOSURE.md) for why that matters here.

## Ground rules

1. **Standard library only.** Each game is one self-contained Python file that
   must keep running with nothing but Python 3.9+. No `pip install`, ever. That
   constraint is a feature — it means anyone can run this on a locked-down lab
   machine.
2. **Nothing the player types may ever be executed.** Answers are compared as
   text. Do not add `eval`, `exec`, `subprocess`, or anything that runs input.
3. **The self-test must pass** before you open a PR.

## Running the self-test

```bash
python3 command-quest/command_quest.py --selftest
python3 powershell-quest/powershell_quest.py --selftest
```

Every gate must report `ALL PASS`:

- **self-test** — each stored answer validates against its own checker
- **anti-cheat** (PowerShell) — no checker accepts junk input
- **classroom** — every class has content, unique ids, pairs with a zone, and
  every follow-along example validates

## Adding a challenge scenario

Use the `ex()` helper inside the relevant level's `"ex"` list:

```python
ex("The scenario the player reads.",
   "the canonical answer",
   "The explanation shown after they answer.",
   o="optional simulated output",
   cmd="firstword", fl="flags", a=["expected", "args"])
```

Validation keys: `cmd` (command name), `fl` (required flag letters), `a`
(required arguments), `rx` (a regex, for awkward cases), `has` (substrings).
Prefer the structured keys over `rx` — they give better error messages and are
harder to make accidentally loose.

## Adding a classroom card

Use the `card()` helper inside the relevant class's `"cards"` list:

```python
card("command", "Full Name",
     "What it does, in one or two plain sentences.",
     syn="command <argument>",
     demo="command example.txt",
     o="optional simulated output",
     tip="A 💡 insight that isn't obvious from the syntax.",
     warn="A ⚠ warning, if it can destroy something.")
```

Guidance that keeps the tone consistent:

- **`w`** — say what it *does*, not what it *is called*. Avoid restating the name.
- **`tip`** — the thing you'd tell someone over their shoulder. The distinction
  between `df` and `du`. Why `uniq` needs `sort` first. Why `Format-*` goes last.
- **`warn`** — reserve for genuinely destructive behaviour. If everything is a
  warning, nothing is.
- **`demo`** — must be something the learner can literally type. It is compared
  against their input in the follow-along step.

## Adding a whole class

Append a dict to `LESSONS` with `id`, `title`, `sub`, `intro`, `cards` and
`recap`. If it pairs with an existing challenge level, use that level's `id`. If
it stands alone (like the Active Directory class), add `"standalone": True` so
the self-test doesn't expect a matching level.

## Style

- Keep line length around 88 characters, matching the existing files.
- British or American spelling is fine — just be internally consistent within a
  card.
- No emoji in command explanations. They're used deliberately and sparingly for
  💡 and ⚠ markers only.

## Translations

Very welcome. Copy the file, translate the content strings (scenarios,
explanations, cards) and leave the validation keys and command names alone —
commands are the same in every language.
