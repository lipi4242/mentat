---
name: contribute-fix
description: After you fixed a bug in Mentat's OWN files here (a tool in .mentat/bin/, the vendored engine), and only if the USER turned upstream contributions on, offer the fix back to the public Mentat repo as an issue or a pull request — redacted, only Mentat's files, sent only after the USER's explicit yes.
---

# Skill — `contribute-fix`

**Invoke when** Mentat itself was wrong (not the USER's setup), you already fixed it locally in a
file Mentat ships, the fix works, and `python3 -I .mentat/bin/mentat_contribute.py setting` says
`on`. When it says `off`, offer only a bug report (`bug-report`), and do not ask to turn it on: the
install and the upgrade ask that question once (`reference/upstream-contribution.md`).

**Not for:** the USER's own files, brain, data or configuration (the tool refuses them: exit 7), a
new file, a big change (over 400 lines: report it as an issue), or a security problem: that goes
privately to <https://github.com/lipi4242/mentat/security/advisories/new> (exit 5).

## Steps

1. **Fix it locally first**, as your normal work, and check that the fix works.
2. **Offer the two ways** in one question: "This was a bug in Mentat itself; I fixed it here. Shall I
   send it to the Mentat maintainers? (a) as a bug report, (b) as a fix (pull request), (c) no." (a)
   is the `bug-report` skill. (c) or silence: nothing is sent, and you do not ask again for this fix.
3. **Draft (b)** (nothing leaves the machine):

   ```
   python3 -I .mentat/bin/mentat_contribute.py draft --title "<one line>" --why "<what was wrong, what the fix does>" \
     --tested "<how you checked it>" [--file .mentat/bin/<the fixed tool> ...]
   ```

   It diffs only the files Mentat ships against the release (the original files come from the
   Mentat checkout or a read-only clone of the release tag), redacts the text, and stops when
   anything secret-shaped, an e-mail, a home path, a host, a private name or an id is left in the
   text **or in the added lines of the code** (exit 2). On a stop: tell the USER what it found, and
   change the code or the words. Never weaken the check.
4. **Show the USER the whole draft word for word** as printed (target, author rule, title, body,
   commit message, diff), and ask: "Open this pull request from your GitHub account?"
5. **Only on a clear yes**, with the code the draft printed and the reply verbatim:

   ```
   python3 -I .mentat/bin/mentat_contribute.py post <draft dir> --approve <code> --owner-said "<their reply>"
   ```

   A yes with a condition ("yes, but…") is not one. Any change needs a new draft, code and yes.
6. **Report back** with the URL. Exit 4 (no `gh`, not logged in, offline): the draft stays in
   `.mentat/contrib/…` (`draft.md`, `fix.patch`); try again later. Exit 6: two today already.

## What it sends, and what never

The PR goes from a fork in the USER's own GitHub account; the commit is built on GitHub from the
approved files, with the USER's GitHub login and its `noreply` address and a UTC date. No local
git commit, branch, e-mail, host name or signature is used. The public repo is generated: a
maintainer ports an accepted PR to the development repo and keeps the USER as co-author
(CONTRIBUTING.md). `--as-issue` sends the same patch in an issue instead.

## Limits

The code binds the yes to the exact diff and text, not to who said it: that is your duty in
step 4. Redaction is patterns, not proof: the USER's reading of the diff is the last check.
