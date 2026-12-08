# RecallX visual checklist

Status meanings: **Implemented** means present in source; **Build verified** means the production build passed; **Browser verified** means checked in the local browser for the listed behavior. A built bundle alone does not count as visual verification.

| Area | Status | Notes |
| --- | --- | --- |
| Brand mark, wordmark, theme-specific mark, favicon and social preview SVG | Implemented | Website assets are in `website/public/brand`; application PNG and Windows ICO are in `assets`. |
| Dark/light website theme | Implemented | Theme toggle and both palettes are present; live browser verification is pending because the local preview cannot be reached by the in-app browser. |
| Interactive WebGL2 aurora and pointer velocity | Implemented | Dye seeding, advection, pressure projection, curl force and click ripple are in the engine. |
| WebGL aurora visible on current desktop preview | Not verified | Production build passes, but this pass could not establish a live browser connection to the local preview. |
| Slow/fast/circular pointer fluid comparison | Not verified | Need controlled interaction checks and screenshots. |
| Aurora over text/buttons without blocking | Implemented | Canvas is pointer-transparent and uses window-level pointer events; detailed browser acceptance remains outstanding. |
| Reduced-motion and unsupported-GPU fallbacks | Implemented | Reduced motion renders a static seeded field; unsupported WebGL receives CSS atmosphere. Needs browser verification. |
| 3D Living Memory Core | Implemented | Lazy-loaded React Three Fiber scene with organic geometry, glass, internal paths, particles and floating objects. |
| Core composition and hero headline | Implemented | Current hero composition and Memory Core are in source; this pass could not establish a live browser connection to verify the render. |
| Floating memory hover/drag behavior | Implemented | Present in scene source; hover/drag acceptance not verified. |
| Storytelling sections and sample search | Implemented | Five scroll scenes, sample search, interactive playground, privacy and setup sections. |
| Premium bento feature showcase | Implemented | Eleven feature cards, including Privacy Control Center; product status labels remain intentionally honest. |
| Interactive Memory Playground | Implemented | Search, graph, timeline, preview, sample AI answer and sample OCR use clearly labeled fictional records; browser acceptance remains pending. |
| Reco companion | Implemented | Eight visual moods and sample-search responses are wired; browser and reduced-motion acceptance remain pending. |
| Cinematic intro particle burst | Implemented | Intro event now triggers the canvas wordmark burst; live visual acceptance remains pending. |
| Responsive/mobile rendering | Not verified | Responsive rules exist; mobile and tablet browser pass outstanding. |
| Keyboard, contrast, reduced-motion acceptance | Not verified | Semantic controls and focus styles exist; needs systematic accessibility pass. |
| Production website build | Build verified | `npm run website:build` passes; chunk-size warning remains for the 3D scene. |
| Raster brand exports, animated/system-tray marks, Open Graph raster and macOS ICNS | Not started | Website currently ships SVG social/brand assets and app PNG/ICO; further export assets are not present. |
| Desktop application UI redesign | In progress | A new pearl/lavender/indigo palette and onboarding styling are in source; full per-screen polish and browser/device verification remain. |
| Product screenshots/video | Not started | No genuine app screenshots or release video assets were available; do not substitute fabricated screenshots. |
