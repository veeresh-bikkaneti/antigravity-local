# Branch status - feat/iron-hero-animated

Base: `feat/vortex-new-ui` @ `2b69b44` (the unpushed vortex layout build), itself on `origin/main` @ `d8cebe9` (#112).

## What this branch is

The vortex home page (slate theme, framed 3D pane, hero pulls one 3D logo per
stop into the #111 vortex), plus one animation pass now that the hero is the
iron suit:

- He hovers: slow bob and sway on the hero root; poses ride on top.
- Reactor pulse: the `cyan_glow` material (chest + eyes) breathes, and flares
  during the celebration.
- Flight contrail: a flicked logo leaves a short cyan particle trail and
  barrel-rolls once across its arc, landing flat as before.
- Living vortex: energy motes rise inside the stack (brighter and faster per
  layer landed); empty ghost rings shimmer while they wait.
- Victory hop when the tenth layer lands.

## Gates

- `npm run build` green (includes check-steps: 10 stops, 8 guide steps).
- Timeline tests 4/4.
- Python suite: 1623 tests, 13 failures - all in `test_site` /
  `test_site_live_fixes`, all asserting the pre-vortex design (same 13 as the
  vortex branch; re-specifying them is a separate, owner-approved step).
- Proof video recorded on the VM by frame-stepping the page clock at 30 fps:
  hover, two flights, the stop-10 landing and hop.

## Pending

- Owner's merge word for the head SHA (PR is draft until then).
- PR #113 (the iron-avatar revert) is a separate, older direction; this branch
  supersedes it in practice, but only the owner closes it.
