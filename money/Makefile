export BLOOD_TOOLCHAIN_AUTO := 0
export BLOOD_OFFLINE := 1
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: all check build verify
all: check verify

check:
	blood check
	blood lint
	blood test --engine vm
	blood test --release
	blood test --engine vm --seeds 256
	blood test --release --seeds 256

build:
	blood build money_cli.main --release --opt 3 -o check-money

verify: build
	python3 -IB benchmark.py
