import Lean

theorem implication_chain (P Q R : Prop) (h₁ : P → Q) (h₂ : Q → R) : P → R :=
  fun hp => h₂ (h₁ hp)

theorem addition_commutes (a b : Nat) : a + b = b + a :=
  Nat.add_comm a b

theorem conjunction_swap (P Q : Prop) : P ∧ Q → Q ∧ P :=
  fun h => ⟨h.2, h.1⟩

#print axioms implication_chain
#print axioms addition_commutes
#print axioms conjunction_swap
