export BLOOD_TOOLCHAIN_AUTO := 0
export BLOOD_OFFLINE := 1
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: all check build test
all: check build test

build:
	blood build cli.main --release --opt 3 -o cli/blood-route

check:
	blood check
	blood lint

test: build
	blood test --engine vm
	blood test --release
	blood test --engine vm --seeds 256
	blood test --release --seeds 256
	python3 -IB tests/check_caps.py
	python3 -IB tests/test_route.py
	python3 -IB tests/test_mcp.py
	python3 -IB bench/test_index.py
	python3 -IB pilot.py examples/orders.json --verify examples/receipt.json
	python3 -IB agensi/blood-route-check/scripts/route_verify.py demo

.PHONY: recount
DATA ?= bench/data
recount: build
	python3 -IB bench/run.py --check bench/results.json --data "$(DATA)"
	python3 -IB bench/curve.py --check bench/curve.json --data "$(DATA)"
