# RecallX UI design system

## Direction

RecallX uses a cinematic “liquid aurora and spatial memory” direction. Midnight surfaces and editorial typography keep the product readable; lavender, ocean blue and cyan are reserved for live accents, focus, and interaction. Atmospheric effects sit behind the interface and never carry essential information.

## Color tokens

| Token | Value | Use |
| --- | --- | --- |
| Midnight | `#050509` | Dark page base |
| Deep navy | `#0B1026` | Atmospheric depth |
| Deep indigo | `#101027` | Secondary depth |
| Elevated surface | `#181824` | Raised panels |
| Royal violet | `#7546E8` | Primary actions |
| Electric purple | `#A855F7` | Active accents |
| Soft lavender | `#A78BFA` | Highlights |
| Pearl lavender | `#C4B5FD` | Headline emphasis |
| Ocean blue | `#2563EB` | Cool depth |
| Aurora cyan | `#22D3EE` | Focus and live detail |
| Soft teal | `#14B8A6` | Secondary cool accent |
| Pearl white | `#F8FAFC` | Primary text |
| Secondary text | `#A1A1B5` | Body copy |

The light theme uses pearl backgrounds with lavender and cyan atmosphere, dark body text, frosted white panels, and softer shadows. It is tuned separately rather than created by inverting the dark palette.

## Type and spacing

- Display and section headings use Manrope; body text uses DM Sans with system fallbacks.
- Hero headings use tight editorial tracking and fluid sizing. On desktop the first line is held together; on narrow screens it can wrap naturally.
- Body copy targets comfortable measure and 1.7–1.85 line-height for descriptive text.
- Use the existing 4/8 px spacing rhythm, 12–24 px panel radii, and thin low-contrast borders.

## Motion and materials

- Motion: `cubic-bezier(.2,.8,.2,1)` for restrained rises and returns; preserve `prefers-reduced-motion` and the visual-effects toggle.
- Glass: translucent surfaces, one restrained highlight, soft backdrop blur, and border lighting on interaction. Keep copy contrast above decoration.
- Aurora: the WebGL canvas is decorative, pointer-transparent, visibility-aware, and GPU-bounded. The seeded dye field is advected by the solver; CSS atmosphere provides the static fallback.
- 3D: one lazy-loaded React Three Fiber scene, capped pixel ratio, pauses offscreen/when hidden, and static CSS fallback.

## Shared controls

Primary action: violet/cyan-lit gradient with clear text. Secondary action: translucent raised surface with visible border. Focus: 2 px cyan outline. Hover: subtle lift, border change, and reflected highlight; do not shift click targets.

## Source of truth

Website tokens and presentation rules live in `website/src/styles.css`; 3D scene materials live in `website/src/MemoryCore3D.tsx`; fluid colors and display composition live in `website/src/FluidSimulationEngine.ts`.
