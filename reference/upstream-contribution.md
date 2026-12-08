# Upstream contribution — the one question at install and upgrade

[Magyarul](upstream-contribution.hu.md)

A reusable step for the first install and for an upgrade. The setting is
`agent.upstream_contributions` in `mentat.json`; **absent means off**. Ask it **once**: when the key
is already there (true or false), the USER has answered, so do not ask again. An upgrade asks only
when the key is missing.

## The question (say it in the USER's words and address form)

> One optional thing: when I run into a bug in Mentat itself, I fix it here anyway. I can also offer
> the fix to the Mentat developers, as a bug report or a ready fix. It would go from your own GitHub
> account, with secrets, e-mails, paths and names removed, and **only after you have seen exactly
> what goes out and said yes**, every single time. Should I offer that? (You can change it any time.)

## Writing the answer

- Yes: `python3 -I .mentat/bin/mentat_contribute.py setting on`
- No, or no clear answer: `python3 -I .mentat/bin/mentat_contribute.py setting off`

Write it either way, so the key records that the question was asked. Turning it on sends nothing
by itself: every contribution still needs its own yes (`skills/contribute-fix`). Without the
setting, a bug report (`skills/bug-report`) is still possible when the USER asks for one.
