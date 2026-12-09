---
name: steward
description: How to look after a pull request Claude opened in this repository - reading every CodeRabbit and Cursor Bugbot review in full, fixing real findings with tests, answering and resolving threads, and reporting back. Use when watching or babysitting a PR, or when a review, review comment or check result arrives on one.
---

# Looking after a pull request

The repository owner wants every bot review handled without having to ask.
Do it on each review that arrives, and again before saying a PR is ready.

## Read every review in full

CodeRabbit puts findings in more than one place. Read all of them, for every
review on the PR, not only the newest:

1. **Inline review comments** (the PR's review threads).
2. **The review body**: "Actionable comments", and the folded sections
   "Additional comments", "Nitpick comments", "Outside diff range comments"
   and "Duplicate comments". These have no thread of their own and are easy
   to miss.
3. **Replies in a thread you already answered**: CodeRabbit often checks a
   fix and points out a new problem in the same reply ("There is a separate
   ... issue").
4. **The summary comment** (the one it edits in place): the pre-merge checks
   table and the merge risk.

Cursor Bugbot posts each finding as an inline comment and one review with a
count ("found N potential issues"). Make sure the count matches the comments
you handled.

Useful calls:

```
gh api "repos/ysetbon/OpenStrandStudio/pulls/<n>/reviews?per_page=100"
gh api "repos/ysetbon/OpenStrandStudio/pulls/<n>/comments?per_page=100"
gh api repos/ysetbon/OpenStrandStudio/pulls/<n>/ccr/review_threads
```

## Handle each finding

- Check it against the code before acting: a bot finding is a claim, not a
  fact. Trace the case it describes, and look for the same mistake nearby.
- Real: fix it, add a test that fails without the fix, and run the test
  files for the code you touched. Trivial and nitpick items that are right
  (a rename, a lint) are fixed too, in the same push as other work.
- Not real: answer the thread with what you traced, and leave it for the
  owner to decide.
- Answer each thread with what changed and in which commit, then resolve
  the threads you fixed.

## Before every push

- Run the tests headless: `QT_QPA_PLATFORM=offscreen python -m pytest <files> -q`.
- Tests that open the real window rewrite `user_settings.txt` at the
  repository root. Restore it with `git checkout -- user_settings.txt` and
  never commit it.

## Report back

After handling a review, tell the owner in a few lines, with a small table:
each finding, whether it was real, and the commit that fixed it (or why it
was left). Say when every thread is resolved, both bots pass on the latest
commit and the PR has no conflicts, so it is ready to merge.

Never approve or merge: that is the owner's call.
