package main

import (
	"fmt"
	"github.com/DATA-DOG/go-sqlmock"
	"github.com/prometheus/client_golang/prometheus"
	"log/slog"
	"strings"
	"testing"
)

func collectWait(t testing.TB, rows *sqlmock.Rows) map[string]float64 {
	t.Helper()
	db, m, err := sqlmock.New()
	if err != nil {
		t.Fatal(err)
	}
	defer db.Close()
	m.ExpectQuery("SHOW CLIENTS;").WillReturnRows(rows)
	ch := make(chan prometheus.Metric, 64)
	if errs, err := queryShowClientsSnapshot(ch, db, slog.Default()); err != nil || len(errs) > 0 {
		t.Fatalf("%v %v", err, errs)
	}
	close(ch)
	got := map[string]float64{}
	for metric := range ch {
		r := readMetric(metric)
		for _, name := range []string{"count", "avg_wait_microseconds", "max_queue_wait_seconds"} {
			if strings.Contains(metric.Desc().String(), "client_snapshot_"+name) {
				got[r.labels["application_name"]+"/"+name] = r.value
			}
		}
	}
	return got
}
func waitRows() *sqlmock.Rows {
	return sqlmock.NewRows([]string{"wait_us", "application_name", "database", "state", "wait", "user"})
}
func TestWaitBoundaries(t *testing.T) {
	for _, us := range []int64{0, 1, 999999, 1000000, 1000001, 2500000, 9000000, 600123456, 3600000000} {
		t.Run(fmt.Sprint(us), func(t *testing.T) {
			rows := waitRows().AddRow(us%1000000, "app", "db", "waiting", us/1000000, "u")
			got := collectWait(t, rows)
			if v, ok := got["app/avg_wait_microseconds"]; !ok || v != float64(us) {
				t.Errorf("want %d us, got %v", us, got)
			}
		})
	}
}
func TestWaitGroups(t *testing.T) {
	rows := waitRows().AddRow("250000", "app", "db", "waiting", []byte("2"), "u").
		AddRow([]byte("750000"), "app", "db", "waiting", "4", "u").
		AddRow(0, "app", "db", "active", 8, "u").
		AddRow(0, "app", "db", "active", 0, "u").
		AddRow(500000, "other", "db", "active", 9, "u")
	got := collectWait(t, rows)
	for k, want := range map[string]float64{"app/count": 4, "app/avg_wait_microseconds": 3750000, "app/max_queue_wait_seconds": 4.75, "other/count": 1, "other/avg_wait_microseconds": 9500000, "other/max_queue_wait_seconds": 0} {
		if v, ok := got[k]; !ok || v != want {
			t.Errorf("%s want %v, got %v", k, want, got)
		}
	}
}
func TestWaitNoState(t *testing.T) {
	rows := sqlmock.NewRows([]string{"user", "database", "application_name", "wait", "wait_us"}).AddRow("u", "db", "app", 1, 35)
	got := collectWait(t, rows)
	if len(got) != 2 || got["app/avg_wait_microseconds"] != 1000035 {
		t.Fatal(got)
	}
}
func BenchmarkWaitSnapshot(b *testing.B) {
	for _, n := range []int{100, 10000} {
		b.Run(fmt.Sprint(n), func(b *testing.B) {
			b.ReportAllocs()
			for i := 0; i < b.N; i++ {
				b.StopTimer()
				rows := waitRows()
				for j := 0; j < n; j++ {
					rows.AddRow(125000, "app", "db", "waiting", j%10, "u")
				}
				b.StartTimer()
				collectWait(b, rows)
			}
		})
	}
}
