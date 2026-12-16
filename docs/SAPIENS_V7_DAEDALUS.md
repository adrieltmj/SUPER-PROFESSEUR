# DAEDALUS 3D — local solid viewer

Adds single-solid wireframe visualization of a box, sphere (three sampled great circles) or cylinder, editable dimensions from 1 to 200 mm, nominal volume, orthographic/perspective views, X/Y/Z axes, horizontal and vertical camera controls, and session reset. CPU-side SVG projection, no GPU dependency or external service. Display uses floating-point calculations, automatic fit, no physical screen calibration, solid surface rendering, assembly, CAD mesh, persistence or physical simulation.

Focused reconstructed local dependency subset: 244 tests and 101 subtests passed, including two new tests; Node.js geometry/projection checks and complete JavaScript syntax check passed. Browser interaction, full application CI and device performance remain unvalidated. No inference, training, compilation or RunPod activation. Main unchanged.
