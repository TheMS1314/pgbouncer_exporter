# Reproduce the missing gauges

The example in the PR is the final sample of v124-1.jsonl. Each line records the two database observations, HTTP metrics in baseline then patched order, and database totals. No bank data or credentials were used.

The test uses Linux, Python 3, Go 1.27.5, PostgreSQL 17.12 tools and PgBouncer 1.24.1 and 1.26.2. Run as a non-root user. Services use temporary private Unix sockets, trust only in the disposable socket directory and HTTP on loopback. Use a fresh copy for reruns because captures are replaced.

## Offline checks

```sh
python3 verify.py | diff -u results.txt -
```

## Rebuild

```sh
git clone https://github.com/meetalbert/pgbouncer_exporter.git base
git -C base checkout --detach b53913d14267f04a41c796e464e7a6d1a0b6b899
git -C base worktree add --detach ../fixed HEAD
git -C fixed apply --check ../prepared-rates.patch
git -C fixed apply ../prepared-rates.patch
(cd base && go build -o ../old .)
(cd fixed && go build -o ../new . && go test -count=20 ./... && go test -race ./... && go vet ./...)
cp fixed/prepared_test.go base/
# Expected failures on base
(cd base && go test -run TestPreparedStatementRateColumns)
```

Put initdb, postgres, pgbench and psql on PATH. Set PG124 and PG126 to directories containing the respective pgbouncer binaries. Run with assertions enabled.

```sh
for version in 124 126; do
  dir="$PG124"
  if [ "$version" = 126 ]; then dir="$PG126"; fi
  "$dir/pgbouncer" -V
  for i in 1 2 3; do
    PATH="$dir:$PATH" python3 live.py ./old ./new >"v$version-$i.jsonl" 2>"run-$version-$i.log" || exit 1
  done
done
python3 verify.py
```

The verifier assumes each run finishes within one 60-second stats period. Samples follow a completed burst, so rates can fall between observations as the denominator grows. We bracket both scrapes instead of requiring exact equality. Each run executes 20 distinct statements per stage × 3 iterations × (1+4+8+16) clients = 1,740 binds. Across six runs that is 10,440 binds. Cumulative values are counted only once per run. The 360 observations are 120 paired scrapes × 3 rates. They measure coverage in this workload, not production prevalence or collection speed.

I checked the public Albert fork's two issue/PR entries and collector history through the tested commit. I found no public correction there. This does not rule out private changes. The patch leaves unrelated new columns, including avg_client_login_count, outside scope. The earlier SHOW CLIENTS fix is absent from both test builds.
