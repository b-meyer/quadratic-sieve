package main

// Test workload used only to collect the CPU profile for the go-1.27-pgo variant:
//   ./build.sh pgo-profile
// It is skipped unless QSP_PGO_VECTORS names a file of decimal N values (one per line), so a plain
// "go test ./..." does nothing here. It is not part of the qsp-cli binary.

import (
	"bufio"
	"os"
	"strings"
	"testing"
)

func TestPGOProfileWorkload(t *testing.T) {
	path := os.Getenv("QSP_PGO_VECTORS")
	if path == "" {
		t.Skip("QSP_PGO_VECTORS not set")
	}
	f, err := os.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := strings.TrimSpace(sc.Text())
		if line == "" {
			continue
		}
		out, _ := solve(line)
		if !strings.Contains(out, `"status":"factored"`) {
			t.Fatalf("%s: %s", line, out)
		}
	}
}
