# V7 inference-only diagnostic preparation
A separate bounded diagnostic will load the pinned V3 CPU FP32 model,
verify the four historical archives, exact source and tokenizer identity,
freeze all parameters, perform one forward pass and two repetitions of
the 76 development/method probes. No optimizer or backward pass.
The diagnostic requires exact historical environment and raw observations,
repeatability, zero gradients and unchanged weights, plus a conservative
budget screen. A failed identity check blocks training; it must not be
silently overridden. The budget screen assumes 1200 seconds remain in a
future training worker and is not a runtime guarantee.
The 224-example separate curriculum is not tokenized by this diagnostic;
it is not part of the matched policy pilot. No external holdout access.
The diagnostic entry is locked and no activation workflow is installed.
A distinct explicit inference-only authorization is needed before running.
