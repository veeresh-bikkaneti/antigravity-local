# Branch: revert/older-page-iron-avatar

## Done
- [x] Reverted PR #112 (d8cebe9, armored hero hologram) — site tree verified byte-identical to #111 (33d653b)
- [x] Swapped the hero avatar: the older page's hero-art SVG stack drawing is now the owner-supplied iron image (site/public/hero/iron-avatar.jpg, 1024x1024, 131 KB)
- [x] CSS sizing for .hero-art-img mirrors .hero-art-svg (520px wide screens, 340px phones)

## Pending
- [ ] Owner review + merge word (owner merges; branch is never merged by the agent)
- [ ] Optional follow-up: add the iron image as a plane inside the older page's 3D scene (scene.js) — the older scene has no avatar, so this is new work, not part of the swap

## Notes
- Older page behavior kept: hero-art is the visible hero on phones and without WebGL/JS; on wide screens with 3D it steps aside for the #stage canvas, exactly as the drawing did.
