# V7 stage 08 — experimental runner draft
The pilot compares reset-on-plateau and accumulate-on-plateau under the same
supervised R1 schedule (24 updates per arm). It does NOT execute the new
84-update curriculum or alter clipping. Save all checkpoints, including
rejected candidates; record actual parameter displacement, optimizer moment
finiteness and step counters. Replay strict decisions, continuity and tensor
digests. Restore the original between arms and after failures. Both arms
must complete for matched exposure; no partial result is qualified.
The only CLI command is --plan. Authorization always raises before any
file access or model load; no training workflow exists. Stage 09 must
implement a separate one-shot authorization, independent wall-clock
supervisor, full journal replay and end-to-end software tests. Actual
runtime and neural benefits remain unverified. No RunPod or promotion.
