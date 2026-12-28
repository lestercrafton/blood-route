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

test:
	blood test --engine vm
	blood test --release
