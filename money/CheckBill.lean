import Std

/- Manual model of rule/src/check.blood, function check_bill, in v0.3.0.
   Assumes a correctly parsed record and the documented semantics of checked
   arithmetic. The proof does not cover the parser, compiler, or input source. -/
namespace CheckBill

structure Invoice where
  usd : Bool
  unit : UInt64
  quantity : UInt64
  fee : UInt64
  claim : UInt64
  spent : UInt64
  cap : UInt64
  complete : Bool
  fresh : Bool

inductive Verdict where
  | currency | zero | overflow | mismatch | incomplete | stale | cap | exact
  deriving DecidableEq, Repr

-- The overflow branches model the failure of checked_mul and checked_add.
-- On success, use actual machine-width operations, including cap subtraction.
def modeled (x : Invoice) : Verdict :=
  if x.usd = false then .currency
  else if x.quantity = 0 ∨ x.unit = 0 then .zero
  else if x.unit.toNat * x.quantity.toNat ≥ 2^64 then .overflow
  else
    let base := x.unit * x.quantity
    if base.toNat + x.fee.toNat ≥ 2^64 then .overflow
    else
      let total := base + x.fee
      if total ≠ x.claim then .mismatch
      else if x.complete = false then .incomplete
      else if x.fresh = false then .stale
      else if x.spent > x.cap then .cap
      else if total > x.cap - x.spent then .cap
      else .exact

-- In the specification all sums and products are unbounded. Compare the
-- entire invoice with the range and the mathematical spending sum with cap.
def specification (x : Invoice) : Verdict :=
  let amount := x.unit.toNat * x.quantity.toNat + x.fee.toNat
  if x.usd = false then .currency
  else if x.quantity.toNat = 0 ∨ x.unit.toNat = 0 then .zero
  else if amount ≥ 2^64 then .overflow
  else if amount ≠ x.claim.toNat then .mismatch
  else if x.complete = false then .incomplete
  else if x.fresh = false then .stale
  else if x.spent.toNat + amount > x.cap.toNat then .cap
  else .exact

private theorem cap_equiv (spent cap total : UInt64) :
    (if spent > cap then Verdict.cap
     else if total > cap - spent then .cap else .exact) =
    (if spent.toNat + total.toNat > cap.toNat then .cap else .exact) := by
  by_cases h : spent > cap
  · have hs := UInt64.lt_iff_toNat_lt.mp h
    rw [if_pos h, if_pos (by omega)]
  · have hs : spent ≤ cap := by
      rw [gt_iff_lt, UInt64.lt_iff_toNat_lt] at h
      exact UInt64.le_iff_toNat_le.mpr (Nat.le_of_not_gt h)
    have hn := UInt64.le_iff_toNat_le.mp hs
    rw [if_neg h]
    have iffCap : total > cap - spent ↔ spent.toNat + total.toNat > cap.toNat := by
      rw [gt_iff_lt, UInt64.lt_iff_toNat_lt, UInt64.toNat_sub_of_le _ _ hs]
      omega
    simp only [iffCap]

theorem equivalent (x : Invoice) : modeled x = specification x := by
  have zero (a : UInt64) : a.toNat = 0 ↔ a = 0 := by
    simpa only [UInt64.toNat_zero] using (UInt64.toNat_inj (a := a) (b := 0))
  simp only [modeled, specification, zero, cap_equiv]
  by_cases hmul : x.unit.toNat * x.quantity.toNat ≥ 2^64
  · have hover : x.unit.toNat * x.quantity.toNat + x.fee.toNat ≥ 2^64 := by omega
    simp only [if_pos hmul, if_pos hover]
  · have hbase : (x.unit * x.quantity).toNat = x.unit.toNat * x.quantity.toNat := by
      rw [UInt64.toNat_mul, Nat.mod_eq_of_lt (by omega)]
    simp only [if_neg hmul, hbase]
    by_cases hadd : x.unit.toNat * x.quantity.toNat + x.fee.toNat ≥ 2^64
    · simp only [if_pos hadd]
    · have htotal : (x.unit * x.quantity + x.fee).toNat =
          x.unit.toNat * x.quantity.toNat + x.fee.toNat := by
        rw [UInt64.toNat_add, hbase, Nat.mod_eq_of_lt (by omega)]
      have hclaim : x.unit * x.quantity + x.fee = x.claim ↔
          x.unit.toNat * x.quantity.toNat + x.fee.toNat = x.claim.toNat := by
        rw [← UInt64.toNat_inj, htotal]
      simp only [if_neg hadd, ne_eq, hclaim, htotal]

#print axioms equivalent
end CheckBill
