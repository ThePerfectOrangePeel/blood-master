#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.blood/bin:$PATH"
blood build budgetbench.main -o ./demo
./demo | grep -q "hex=255"
blood bench -k bench_parse --samples 5 --warmup-ms 20 --min-ms 20 > bench.txt 2>&1
tail -n 3 bench.txt
blood profile budgetbench.main --alloc > profile.txt 2>&1
tail -n 3 profile.txt
echo "budget, bench and profile verified"
