---
name: verify-exports
description: Check that Speaker Designer's fabrication files are safe to build from - crossover Gerbers have no shorts or open nets, panels reassemble to the simulated volume, every port gets its hole. Use after changing xoboard.py, pcb_router.py, export.py, ports.py, cabinet.py or sub.py, and before a release.
---

A wrong export costs the user real wood, copper and drivers, so check the files themselves, not only the model.

1. Build once, then mount the working tree so edits need no rebuild:
   `docker build --build-arg DEV=1 -t speaker-designer:verify .`
2. Run both at the same time, from the repo root:
   - `docker run --rm -v "$PWD/app:/srv/app:ro" -v "$PWD/tests:/srv/tests:ro" -v "$PWD/scripts:/srv/scripts:ro" speaker-designer:verify pytest -q tests/test_audit_regressions.py tests/test_xoboard.py`
   - `docker run --rm -v "$PWD/app:/srv/app:ro" -v "$PWD/.claude/skills/verify-exports:/skill:ro" speaker-designer:verify python /skill/gerber_raster.py`
3. `gerber_raster.py` redraws the exported Gerber files as pixels and flood-fills them. It shares no code with the router, so it catches writer bugs the router's own check cannot see. Every line must end in `OK`.
4. If you changed how a panel or port is placed, open the DXF and compare the hole position with the design by hand.
5. Remove the image you built: `docker rmi speaker-designer:verify`.

Report the failing board or panel with its design input. Never loosen a clearance to make a check pass.
