"""Check the source pin and re-run the Lean proof with an existing compiler."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
RULE_HASH = "5fee6c237393989067e5c535e32bf6ed4de6fe40ceefaa8f53405320386354b2"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lean", required=True, type=Path,
                   help="Path to an installed Lean 4.19.0 compiler binary")
    lean = p.parse_args().lean.resolve(strict=True)
    if sha256((HERE / "rule/src/check.blood").read_bytes()).hexdigest() != RULE_HASH:
        raise SystemExit("Rule changed. Reconcile the model with check_bill before updating the pin.")
    version = subprocess.check_output([lean, "--version"], text=True)
    if "version 4.19.0," not in version:
        raise SystemExit(f"Expected Lean 4.19.0, got {version.strip()}")
    result = subprocess.run([lean, "CheckBill.lean"], cwd=HERE, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=90)
    print(result.stdout, end="")
    result.check_returncode()
    prefix = "'CheckBill.equivalent' depends on axioms: ["
    output = result.stdout.strip()
    if (not output.startswith(prefix) or not output.endswith("]") or
            set(output[len(prefix):-1].split(", ")) != {"propext", "Classical.choice", "Quot.sound"}):
        raise SystemExit("Unexpected diagnostics or dependencies. Inspect the proof.")
    print("Verified the v0.3.0 rule fingerprint and the Lean model equivalence theorem.")


if __name__ == "__main__":
    main()
