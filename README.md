# CollapseCAD kinematics evaluation

Original parametric box geometry and folding kinematics from the CollapseCAD
research project, now runnable without FreeCAD or third-party packages.
**Source available for local noncommercial evaluation, not OSI open source.**

    python3 -m unittest discover -s tests -v
    python3 demo.py

The demo prints a JSON table of modeled roof heights and component bounds for
three nominal container variants at five folding positions. Source comes from the pinned research snapshot with one explicit correction:
rotation_z originally constructed 15 rather than 16 matrix elements and failed
the first kinematic run. RELEASE-PATCH.diff records the corrected homogeneous
rotation. Demo and unittest wrapper are new.

## What is verified
Bounded arithmetic/geometric checks: deployed envelopes, nominal roof endpoint
heights, staging order, finite transformed vertices, leaf counts and basic
separating-axis collision primitives. The development profile explicitly refuses
certification release.

## What is not verified
This is a simplified box-based kinematics subset, NOT the detailed native
FreeCAD package, fabrication drawings, a physical mechanism, collision-free
mechanism certification, finite-element validation, rated lifting/stacking loads,
or ISO/CSC approval. Parameters, material properties and max_gross_kg are
research inputs, not certified ratings or construction instructions.
No person should build, lift or transport cargo based on this demonstration.
Invalid/nonfinite arbitrary input handling is not comprehensively hardened.
No source history, supplier documents, standards PDFs or simulation assets are included.

See PROVENANCE.json and VERIFICATION.md for the exact scope. Earlier showcase
counts and rendered-CAD claims are historical and not reproduced by these tests.
