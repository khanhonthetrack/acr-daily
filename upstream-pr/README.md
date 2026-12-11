# Sending the remixer fixes to ACR Remixer (vale981/acr-remixer)

This folder holds our four remixer fixes, ready to propose to the original project as a pull request (PR). The fixes are the same as the code in `remixer/` that ACR Daily already ships as `0.4.5-acrd.1`.

- `0001`–`0004 *.patch`: one file per commit, made against upstream `main` at 4595341. Upstream has not moved since.
- `acrdaily-fixes.bundle`: the same commits as a git bundle.
- `PR.md`: the pull request title and text, following their template.

Before preparing this, I checked the commits against the project's own rules (AGENTS.md):
- `ruff format`, `ruff check` and `reuse lint` are clean
- 153 tests pass
- each commit covers one change and says how it was checked

## Easiest way: let Claude do it

1. On https://github.com/vale981/acr-remixer, press **Fork**. This gives you your own copy, `khanhonthetrack/acr-remixer`.
2. Let the Claude GitHub App reach that fork: github.com/settings/installations → Claude → Configure → Repository access → add `acr-remixer`.
3. Ask Claude to "open the remixer PR". It pushes the branch to your fork and opens the pull request with the text in `PR.md`.

## By hand

```
git clone https://github.com/<you>/acr-remixer && cd acr-remixer
git checkout -b acrdaily-fixes
git am /path/to/upstream-pr/0*.patch
git push -u origin acrdaily-fixes
```

Then on your fork's page click **Contribute** → **Open pull request**, and paste the title and text from `PR.md`.

The commits are authored by "Claude" and carry a `Co-Authored-By` trailer, which the project accepts for AI help. To make yourself the author, run this before pushing:

```
git rebase 4595341 --exec 'git commit --amend --no-edit --reset-author'
```

If you'd rather not open a pull request, open an issue at https://github.com/vale981/acr-remixer/issues instead. Describe the problems and link to this folder, so the fixes aren't lost.
