# Contributing

Start with a public or synthetic failure that another developer can reproduce. Describe the expected decision, the actual decision and the evidence that distinguishes them. Include a regression test and keep the English and French walkthroughs aligned.

With Python 3.11+ and Google Chrome installed, use a fresh virtual environment at the source root.

```sh
python -m pip install ".[test]"
python -m ruff check src tests experiments observatory
python -m pytest -q
python -m experiments.temporal_benchmark
```

Tests use fixtures, loopback HTTP and intercepted browser traffic. Do not add paid requests to CI. Document optional live experiments separately. Keep credentials, personal data and raw captures out of contributions. See [security](SECURITY.md). Contributions are made under the [Apache License 2.0](LICENSE).
