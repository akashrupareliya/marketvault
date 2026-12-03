# Contributing

Install the test extra and run `python -m pytest -q`. Keep fixtures synthetic and labeled. Do not commit provider datasets. New provider adapters must document current rights, price basis, timestamp semantics, real test results and selective-download behavior. Preserve point-in-time invariants. Change the source under src/marketvault, then run scripts/build_cloud.py to regenerate the minimal hosted runtime.
