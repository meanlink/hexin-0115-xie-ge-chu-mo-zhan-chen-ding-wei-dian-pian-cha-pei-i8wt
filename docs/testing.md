# Tests

Run `python3 -m unittest discover -v` from the project directory. The suite opens temporary stores and does not require the deployed API.

`tests/test_shift.py` covers the opening rebound-sampling scenario: style-distinct batch shares (甲批 `1/4`, 乙批 `3/4`) despite repeated 甲 retests, the naive `low-force-samples` limit trap, the risk-first proposed batch (`lot-jia`), unique per-shift submission under real threads and retry stability, and the `shift_batch_held` freeze blocking `mount-spacer`/`issue-pads` while the other lot issues normally. `tests/test_shift_perf.py` builds 32768 valid samples across four styles and enforces that at least 95 of 100 `shift-candidates` calls finish within 3 milliseconds with the shares and proposed batch in every response. The timing test warms the pooled read connection first and disables GC in the measurement window; run it on an otherwise idle machine when evaluating absolute latency.

Where pytest is already available, `pytest -q` may run the same unittest-compatible suite. Deployment and the standard-library test runner require no package installation. Use `python3 -m app demo` to replay the domain example as a JSON document and `python3 -m app shift` to replay the shift sampling, concurrency, freeze and latency contract.
