set -eu
for i in 1 2 3 4 5; do
    order='exporter fixed'
    if ((i%2==0)); then order='fixed exporter'; fi
    for p in $order; do
        echo "$p $i"
        (cd "$p" && GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkWaitSnapshot$' -benchmem -benchtime=30x -count=1)
    done
done
