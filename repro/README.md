# Client wait reproduction

The checked-in JSONL files contain local, synthetic observations. Run these commands in this directory with Python 3 and assertions enabled to check the saved measurements.

```bash
python3 verify.py | diff -u results.txt -
python3 summary.py | diff -u timing.txt -
```

To rerun, use a disposable copy of this directory because the scripts overwrite the samples. Use Linux, Go 1.24+ and a non-root user with initdb, postgres, psql and pgbouncer on PATH. Tested on PostgreSQL 17.12 and PgBouncer 1.24.1. The harness uses temporary private Unix sockets, local trust authentication and loopback-only metrics endpoints. No production credentials or existing database needed.

```bash
git clone https://github.com/TheMS1314/pgbouncer_exporter.git fixed
git -C fixed checkout --detach origin/fix/client-wait
git -C fixed worktree add --detach ../exporter b53913d14267f04a41c796e464e7a6d1a0b6b899
(cd exporter && go test ./... && go build -o ../old .)
(cd fixed && go test ./... && go test -race ./... && go vet ./... && go build -o ../new .)
cp fixed/wait_test.go exporter/
bash bench.sh >bench.log
python3 summary.py
for i in 1 2 3; do python3 live.py ./old ./new >paired$i.jsonl 2>run$i.log || exit 1; done
CADENCE=15 python3 live.py ./old ./new >cadence.jsonl 2>cadence.log
grep 'Both queries completed' cadence.log
python3 verify.py
```

The two HTTP endpoints are sampled sequentially between reads of SHOW CLIENTS. Exact times vary with scheduling. Run on an idle host so the 48 samples finish before the short hold expires. Optional plotting requires matplotlib.
