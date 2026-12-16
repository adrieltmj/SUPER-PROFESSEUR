# IDENTITAS 08 — HEPHAESTUS LAB
Bounded offline dimensionless harmonic oscillator, x'=v, v'=-x.
Euler and classical RK4 compared at equal step size; RK4 also at half step.
Analytic sine/cosine reference, maximum Euclidean state error and absolute
energy drift at grid points. Input/report SHA-256, reproducibility within the
same environment (not a cross-platform floating point guarantee).
Initial conditions in [-100,100], duration 0.01–20, 20–5000 base steps,
step size <= 0.25, up to 10000 refined steps and 20000 total iterations.
17 isolated local pytest tests passed in 0.06s.
Demonstration x0=1,v0=0,duration=6,steps=60: maximum state errors
Euler 0.3486138052821389, RK4 4.999502979427098e-06,
refined RK4 3.1249224751362777e-07. No empirical validation implied.
This is a single analytic benchmark, not a universal numerical solver.
No journal integration, arbitrary equations, adaptive step selection,
independent replication or neuronal execution. No new GitHub Actions,
training, compilation or RunPod activation.
