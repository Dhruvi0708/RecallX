# Immersive website visual checklist

Last implementation review: 2026-12-04. Items stay unchecked until the deployed or locally reachable page has been visually and interactively reviewed in a browser. The preview server ran in the coding environment, but Chrome on the desktop could not reach its loopback address; no visual item is marked verified.

## Components

- [ ] R3F Memory Core with procedural glass-like geometry, pointer response and static fallback — implemented; browser verification pending.
- [ ] Orbiting 3D document forms, interactive hover lighting and neural connections — implemented; browser verification pending.
- [ ] Particle field, procedural geometry deformation and atmospheric light ribbons — implemented; browser verification pending.
- [ ] GLSL aurora, pointer ripple, dissolving cursor trail and click wave — lightweight art-directed shader implemented; it is not a full Navier–Stokes fluid simulation; browser verification pending.
- [ ] Scroll-activated file gathering, search moment, knowledge connection and privacy scenes — implemented; browser verification pending.
- [ ] Draggable, searchable sample Memory Playground — implemented; browser verification pending.
- [ ] Feature micro-visuals, cursor tilt, glass highlight and magnetic primary buttons — implemented; browser verification pending.
- [ ] Persistent light/dark theme and effects toggle — implemented; browser verification pending.
- [ ] Mobile layout, reduced-motion behavior, low-power rendering, offscreen/tab pause, WebGL fallback and resource cleanup — implemented; browser verification pending.
- [ ] Actual desktop application spatial showcase with verified screenshots — not implemented; no genuine screenshots are available in the repository, and the illustrative mock UI was removed.
- [ ] Full-screen fluid refraction of underlying page content and fluid-style custom pointer trail — partial; the current shader draws a dissolving light trail and ripples in its own atmospheric layer.
- [ ] Independent mobile-device and browser-compatibility review — pending.
- [ ] Vercel preview deployment, download endpoint and release asset verification — pending deployment/release.

## Required browser review

1. Run `npm run website:dev` on a machine where the browser can reach the Vite server, or deploy a Vercel preview.
2. Inspect `/`, `/features`, `/demo` and `/download` in desktop and mobile widths.
3. Confirm visible 3D geometry and shader fallback; test pointer movement, orbit-file hover, Memory Playground drag/search, theme/effects toggles and keyboard focus.
4. Emulate reduced motion and disable WebGL; confirm all content and navigation remain usable.
5. Open a real GitHub release before validating installer links and checksum display.
6. Check a production browser performance trace before publishing performance claims.
