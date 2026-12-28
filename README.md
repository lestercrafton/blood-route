# blood-route 0.1.0

An exact-match baseline for reusing reviewed intent labels. Experimental, read-only.
Build with an existing Blood 0.0.21 toolchain using `make`. Use `cli/blood-route`
for one JSON request or add `--session` for a stream of newline-separated requests.

```sh
echo '{"op":"route","mode":"exact","text":"hello","example":"hello","label":"greeting","scope":"support:v1","saved_scope":"support:v1","reviewed":true,"conflict":false,"fresh":true,"needs_human":false,"missing":false,"stalls":0}' | cli/blood-route
```

All evidence comes from the host. A local match is a suggestion for a queue,
never permission to act. On the [CLINC150](https://github.com/clinc/oos-eval)
full validation set, an exact training lookup handled 3 of 3,100 requests.
Only one matched the gold label. Treat even identical text as ambiguous.

MIT OR Apache-2.0
