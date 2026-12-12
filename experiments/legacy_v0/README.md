# Superseded scripts of the submitted version (V0)

`comparative_study.py` and `bpi2019_realworld.py` produced the results of the
originally submitted manuscript (now in `experiments/results/legacy_v0/`).
They are kept for traceability only and are **superseded** by
`experiments/revision_r1.py` and `experiments/revision_r2.py`.

Known problems corrected in the revision:

* `bpi2019_realworld.py` called `token_replay.Variants.TOKEN_BASED`, an
  attribute that does not exist in pm4py's token-replay module; the
  `AttributeError` was caught and the pm4py fitness was recorded as NaN.
* The same script set pm4py's precision to 1.0 instead of computing it, and
  timed only pm4py's DataFrame-to-EventLog conversion, not the same task as
  ERP-ProcessMiner.
* Quality was scored on the cases used for discovery, with different methods
  for the two tools.

`revision_r1.py` still imports `comparative_study.py` for the five line-count
scenarios of Table 1, which did not change; its synthetic-log generator is
copied into `revision_r1.py` and reproduces the original event counts exactly.
