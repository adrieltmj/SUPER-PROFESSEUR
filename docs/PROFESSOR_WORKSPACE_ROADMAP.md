# PROFESSOR WORKSPACE — extension indépendante
Owner requested 20 tool packs and authorized beginning development. Branch extension/professor-workspace forks validated LOGOS OMEGA integration at 2e367be996a827c491860c552d0f20b009936916. No changes to training branch or main; no GPU, promotion, or release qualification.
 
| Pack | Planned deliverables | State |
|---|---|---|
| 1 Mathematics | exact calculator, symbolic functions, matrices, formulas, derivations | initial exact binary operations implemented; CI pending |
| 2 Measurement | units, conversion, constants, dimensional analysis | initial 14 families, exact factors and absolute temperatures implemented; CI pending |
| 3 Programming | editor, syntax, files, debugging, isolated execution | plain text/code editor, local UTF-8 import/export only; CI pending |
| 4 Whiteboard | drawing, geometry instruments, export | planned |
| 5 Geometry | 2D/3D, graphs, angles, vectors | planned |
| 6 Physics | simulations and measurement instruments | planned |
| 7 Chemistry | periodic table, molecules, equations, educational simulations | planned |
| 8 Biology | anatomy, microscopy, genetics | planned |
| 9 Scientific spreadsheet | data, formulas, statistics, charts, CSV | planned |
| 10 Documents | reports, Markdown, LaTeX, export | planned |
| 11 Research | publications, sources, hypotheses, experiments, reproduction | planned |
| 12 AI lab | datasets, model analysis, bounded experiment controls | planned |
| 13 Teaching | courses, exercises, exams, feedback, progression | existing scoped tools; extension planned |
| 14 Presentations | diagrams, slides, maps and timelines | planned |
| 15 Languages | translation, dictionaries, pronunciation | planned |
| 16 Multimedia | image/document interpretation, annotation | planned |
| 17 Geography and astronomy | maps, globe, orbits | planned |
| 18 Engineering | scientific/technical/industrial drawing, orthographic and sectional views, dimensions, circuits, structures, CAD, logic | initial block views implemented; CI pending |
| 19 Memory and continual learning | provenance, versioning, regression | planned, G5 separately tracked |
| 20 Control centre | resources, permissions, local backup | planned |

Phase 1 adds /workspace, linked from existing local atelier; no external assets. Exact rational operations and dimensional-family conversion, bounded input, no eval. French workspace UI initially, bilingual unit family labels. Text editor is not a full IDE; no code execution, persistence, syntax highlighting or server-side file access. Downloads initiated by user, imports limited to 64 KiB UTF-8. No automatic training or online search. Further work: validate browser and API, add bounded visualization/whiteboard, then expand based on tests. Do not label any pack finished merely because initial tools exist.

## V2 — Éditeur et tableau blanc

V1 validated in CI 49341262524: five jobs, Python 961 passed/12 skipped/1 warning, Chromium 9 passed. V2 adds synchronized editor line numbers, selected-line indentation/dedentation, optional simple Python keyword preview rendered as text (not a parser, comments/strings not lexically distinguished), UTF-8 import refresh. Canvas 1200×700: pointer drawing, color, width, line/rectangle/ellipse, white eraser, bounded 160 strokes ×1000 points, undo/redo, confirmed clear, explicit PNG download. Local memory only. No AI recognition, mathematical geometry certification, actual code execution, persistence, or training. Two Chromium journeys added, pending CI. Function plotter and geometry measurements remain next milestones. No changes to integration or main.

## V3 — Fonctions et géométrie numérique

V2 CI 49343007154 all five passed: 961 Python / 12 skipped / 1 warning, 11 Chromium. V3 adds seven fixed function families (linear, quadratic, cubic without x² term, sine, cosine, absolute value, reciprocal), 401 samples, discontinuity break at reciprocal pole, no eval; approximate plots, not symbolic analysis. Coordinate construction of triangle and circle, exact rational area of triangle and symbolic pi factors of circle, approximate lengths/angles/perimeters, equal-scale geometry canvas, user PNG exports. Strict bounded input, degenerate triangles and nonpositive radii rejected. Instruments are coordinate-based, not draggable physical rulers/protractors. 17 Python cases and one Chromium journey pending CI; no 3D, arbitrary expressions, neural tool invocation or GPU. No training branch/main changes.

## SCIENTIFIC LAB V1 — Physics and technical drawing foundation

V3 CI 49344754231 all five jobs passed, Chromium 12 passed. Owner explicitly requested scientific, technical and industrial drawing; extend pack 18 without counting a new pack. Initial exact idealized constant-acceleration motion and resistor models, work-energy identity, approximate sampled scientific graph and explicit PNG export; no hardware connection. Parametric rectangular block: three labelled orthographic views with shared visual scale, dimension labels, exact surface and volume, educational cartouche, PNG export. No standardized projection layout or certified print scale, no fabrication approval. Roadmap: scientific annotated diagrams, laboratory schematics, vectors and data figures; technical drawing primitives, snap/grid, scales, dimensioning and symbols, orthographic/isometric views, sections and hatching, editable layers; industrial assemblies, exploded views, tolerances and fit references, materials, BOM, revision cartouches, CAD import/export and validation against applicable standards before any manufacturing claim. Full CAD, physical simulation, and all other lab domains remain planned. Sixteen Python tests and one Chromium journey added; pending CI. No neural or GPU changes.

## SCIENTIFIC LAB V2 — 3D representation and animation

V1 CI 49345961642 all five passed, Python 994 passed/12 skipped/1 warning, Chromium 13 passed. Owner explicitly added a 3D space for representation and animation to packs 5, 6, 14, 18. V2 provides closed convex meshes (box, 32-sided cylinder, 24×12 sphere), mm coordinates, ideal symbolic volume, CPU Canvas orthographic rendering, isometric/front/top/side views, adjustable yaw/pitch/zoom, pointer rotation, wireframe, user-controlled rotation playback/pause/speed, stop when hidden, PNG and OBJ exports. Curved meshes approximate geometry; no manufacturing approval, material physics, arbitrary CAD editing, animation timeline/keyframes, video or multi-object assembly. Adds ideal equal-height projectile trajectory with constant gravity/no drag and approximate range, peak and duration, plot and PNG. Fifteen Python cases and two Chromium journeys pending CI. Remaining: optics, precision drawing/sections/hatching/SVG, further 3D animation and complex scientific scenes. No GPU or neural changes.

### V2 browser regression correction
CI 49347699099 browser: 14 passed, one failed because Playwright wait_for_function(string) uses eval forbidden by existing CSP. Replace only this polling predicate with bounded Python polling of the real range input. Keep animation advancement assertion, CSP, application implementation and all other tests intact. Full CI rerun required before further feature development.

## SCIENTIFIC LAB V3 — Multi-object assembly and timeline

V2 corrected CI 49348242648 all five passed, Python 1009 passed/12 skipped/1 warning, Chromium 15 passed. Separate assembly studio: up to eight validated box/cylinder/sphere parts, editable dimensions, initial position and final displacement/rotation around Y, two linear keyframes, fixed camera bounds across the whole timeline, playback/pause/scrubbing, example exploded assembly, per-part colors, front-independent camera yaw/pitch, current pose PNG and OBJ, scene definition JSON export. Strict server validation, rejected edits keep last good scene. No collision checking, constraints, simulation dynamics, arbitrary keyframes, import, certified CAD or manufacturing approval. Canvas painter sorting is approximate for intersecting parts. Fourteen Python cases and one Chromium journey added; CI pending. Sections/hatching, optics, more scientific animations remain planned. No neural/training/GPU changes.

## SCIENTIFIC LAB V4 — Precision sections and geometrical optics

V3 CI 49350514745 all five passed; Python 1023/12 skipped/1 warning; Chromium 16. Adds straight open tube axial section with hatched material, bore, end view, centerlines, shared visual scale and exact rational dimensions/π factors for area, volume and surface. SVG generated with fixed DOM elements and text labels, explicit vector export, no arbitrary SVG import. Ideal planar interface Snell/reflection simulator, indices 1–10, incidence 0–<90°, critical angle and total internal reflection, 1e-12 numerical tolerance, ray diagram and PNG. No ISO certification, tolerances, print scale, manufacturing approval, wave optics, intensity or polarization model. Seventeen Python cases and one Chromium journey pending CI. Molecular visualization remains next milestone; no GPU or neural changes.

## CHEMISTRY LAB V1 — Reference, conservation and molecular representation

V4 CI 49352330563 all five passed; Python 1040/12 skipped/1 warning; Chromium 17. Adds 118 symbols/atomic numbers and interactive periodic layout (f-block separate), 47 rounded teaching masses (36 first elements plus 11), bounded neutral formula parser with parentheses, molar mass and solution concentration, exact rational conservation matrix with unique positive integer coefficients for up to eight supplied neutral species. No reaction feasibility, synthesis instructions, ionic/redox balancing, hydrates or isotopic chemistry. Five schematic 3D ball-and-stick models with rotation and PNG; not measured molecular geometries or simulations. 26 Python cases and one Chromium journey pending CI. No neural/GPU changes.

## BIOLOGY LAB V1 — Cell anatomy, Mendelian inheritance and schematic animation

Chemistry CI 49354489981 all five passed; Python 1066/12 skipped/1 warning; Chromium 18. Adds animal and photosynthetic plant cell diagrams, selectable organelle labels and roles, schematic zoom, exact single-locus two-allele Punnett crosses, six-step mitosis/cytokinesis animation, fixed fictitious DNA complement in a rotatable schematic helix, explicit PNG export. No real microscopy, calibrated size, clinical predictions, gene function or biological sequence analysis, measured atomic structure, organ anatomy or molecular dynamics. 17 Python tests and one Chromium journey pending CI. No neural/GPU changes. Next planned: scientific spreadsheet/data analysis, then deeper biology and anatomy as separate milestones.

## SCIENTIFIC DATA STUDIO V1 — Numeric table and statistics

Biology CI 49356476664 all five passed; Python 1083/12 skipped/1 warning; Chromium 19. Adds bounded 200-row two-column editable table, exact-rational intermediate arithmetic, limited same-row Y formulas, descriptive statistics, sample variance/SD and type-A uncertainty assuming independent repetitions, ordinary least squares and correlation with degenerate-case handling, scatter/line/histogram charts, validated UTF-8 X,Y CSV import and numeric CSV/JSON/PNG exports, exact binomial normalization for 1–100 trials. CSV exports evaluated numeric values (not raw formulas), displayed values approximate; no arbitrary spreadsheet functions, cell references beyond X, XLSX, uncertainty propagation, causal inference, or calibrated instrumentation. Twenty-nine Python tests and one Chromium journey pending CI. No neural/GPU changes.

## SCIENTIFIC DOCUMENT STUDIO V1 — Structured research reports

Data CI 49358452076 all five passed; Python 1112/12 skipped/1 warning; Chromium 20. Adds a five-section research report editor, title/author, up to 12 literal LaTeX equation sources and 30 manual bibliographic entries, restricted DOI syntax, server-validated draft JSON reimport, safe DOM preview and escaped standalone printable HTML and Markdown export. Exports contain no active scripts or externally fetched resources. References not verified; no TeX compilation, rich-text/Markdown parsing, PDF/DOCX engine or automated scientific validation. Sixteen Python cases and one Chromium journey pending CI. No neural/GPU changes.

## RESEARCH INTELLIGENCE STUDIO V1 — Traceable hypothesis ledger

Document CI 49359813608 all five passed; Python 1128/12 skipped/1 warning; Chromium 21. Adds a single testable hypothesis and prediction, 30 manually entered sources with locators, 60 attributed observations with explicit support/contradiction/inconclusive stance and limitations, 20 experiment records with planned/reported/independent-reported status. Strict reference integrity, duplicate observation checks, required limitations, explicit disagreement flag, canonical SHA-256 snapshot and validated JSON import/export. Counts are descriptive, not truth scores. Sources, evidence, reproducibility and independence are unverified; no external retrieval, automatic scientific validation, memory promotion, neural update or GPU. 22 Python cases and one Chromium journey pending CI. Next: search/retrieval with provenance and independent review gates before controlled knowledge integration.

## ULTIMATE PROMETHEUS V1 — Opt-in Crossref bibliographic search (ch. 011)

Research CI 49361941339 all five passed; Python 1150/12 skipped/1 warning; Chromium 22. Reuses the existing fixed Crossref metadata adapter (no redirects, 256 KiB response bound, socket timeout). Local atelier search disabled by default; operator sets SP_WORKSPACE_RESEARCH_NETWORK=1 and each request requires explicit consent to send a public topic. One concurrent request per app plus two-second cooldown, 1–20 results, safe text DOM, fixed DOI link, SHA-256 metadata identity, manual source addition to the hypothesis ledger and JSON export. No persistence, full text, verification of claims or retractions, automatic learning or paid inference. Tests use mocked provider, not live network. Twelve Python cases and one Chromium journey added. Local-only prototype; no public deployment. Ultimate 200-chapter roadmap is proposed, not a maturity claim.
