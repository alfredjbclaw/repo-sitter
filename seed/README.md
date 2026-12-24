# durfmt

Tiny CLI that turns a number of seconds into a human-readable duration.

```
$ durfmt 3725
1h 2m 5s
$ durfmt --long 90
1 minute 30 seconds
$ echo 86400 | durfmt -
1d
```

## Install

```
pip install durfmt
```

## Flags

| flag | meaning |
|---|---|
| `--long` | spell units out |
| `--max-units N` | keep only the N largest units (default: all) |
| `-` | read seconds from stdin |

## Development

Work happens on `dev`; `main` is released from tags. Please open an issue with a reproducible example before sending a PR.

MIT licensed.
