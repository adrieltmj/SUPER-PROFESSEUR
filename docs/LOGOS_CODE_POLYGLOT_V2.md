# LOGOS CODE EXTREME — polyglot pilot V2

This small original curriculum extends the existing Python/SQL phase with JavaScript, TypeScript, C, C++, Go, Java, Kotlin, Bash and Rust. The generator has 36 distinct prompts across four algorithm families, with 18 train, 9 validation and 9 held-out rows. The held-out family is excluded from training. Do not interpret repeated cross-language algorithms as independent benchmark tasks.

Run: python tools/logos_code_polyglot_v2.py /tmp/logos-code-polyglot --verify

Only execute bundled trusted reference programs with this script. Model-generated code requires a separate isolated sandbox without network, secrets, privileged access or host mounts. Do not train on unverified Rust rows; the local Rust compiler was missing. The output is a curriculum source, not a tokenizer-preflighted SFT pack. The reference checks validate examples, not neural competence. No model weights modified.

Next: richer real repository repair, cross-file integration, language idioms, migration, compiler diagnostics, numerical algorithms, and independent hidden tests. Use a separate adapter, compare against frozen V2 on identical tasks, and reject scientific regressions before promotion. No paid compute or automatic deployment.

Benchmark targets (published OpenAI comparison, not LOGOS scores): Terminal-Bench 4.1 67.3% Astra / 65.8% Fable; FrontierCode-AA 2.0 48.4% / 48.8%; Vals Code Migration 89.6% / 85.8%; Terminal-Bench-Science 0.1 78.9% / 74.6%. Source: https://openai.com/fr-FR/index/introducing-gpt-6-3-astra/ . Match harness, budget, tools and versions before comparing.
