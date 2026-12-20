# commitlint-py

A small, zero-dependency Python CLI that checks Git commit messages against the [Conventional Commits](https://www.conventionalcommits.org/) format.

I wrote this because I wanted a quick commit message check for Python repos and Git hooks without pulling in Node.js or a pile of packages.

## Install

Requires Python 3.9+.

```bash
pip install .
```

Or run the script directly without installing:

```bash
python3 commitlint_py.py "feat(cli): add range check"
```

## Usage

Check a single message:

```bash
commitlint-py "fix(parser): handle blank lines"
```

Check a commit message file (handy for a `commit-msg` Git hook):

```bash
commitlint-py --file .git/COMMIT_EDITMSG
```

Check a range of commits in CI:

```bash
commitlint-py --range main..HEAD
```

Read from stdin or print JSON output:

```bash
echo "docs: add usage examples" | commitlint-py -
commitlint-py --range HEAD~3..HEAD --json
```

### Options

- `--max-length N` — max subject length (default: `72`)
- `--types feat,fix,docs` — override allowed commit types
- `--strict` — also lint `Merge`, `Revert`, `fixup!`, and `squash!` commits
- `--json` — output results as JSON

## Using as a Git hook

Create `.git/hooks/commit-msg` and make it executable (`chmod +x .git/hooks/commit-msg`):

```sh
#!/bin/sh
commitlint-py --file "$1"
```

## Running tests

```bash
python3 -m unittest -v
```

## License

MIT
