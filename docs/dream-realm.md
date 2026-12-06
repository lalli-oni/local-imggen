# lil tulu's dream realm (viewer app design, #137)

The viewer uses Þór's **lil tulu design system** (the "Lil' Tulu Design System" artifact, "Abyss" theme). Its tokens are
copied into `app/src/app.css` (same names as the design system's `tokens.css`, plus short aliases like `--bg`, `--panel`,
`--accent` that the components use). Nothing else holds colours, radii, fonts or shadows. To follow a design-system change,
update the token block at the top of `app.css`.

- **Look**: dark only, as in the design system (it has no light theme). Green-tinted abyss ground, tulu green/ooze as
  the action colour, eldritch purple for stage/magic chips, amber for eyes and warnings, 1px ooze hairlines, glass
  header (blur 18px), no heavy shadows inside panels, ooze focus ring, hover lift + glow, press squish.
- **Type**: Fredoka (display, titles, wordmark), Figtree (UI), JetBrains Mono (prompts, code), Kalam bold (lil tulu's
  voice, the speech line on the home page). Self-hosted woff2 in `app/static/fonts/` so the PWA works offline.
- **Mascot**: the design system's head icon (`app/static/tulu/tulu-sticker.svg` in the header, `tulu-none.svg` on the
  home page; icon files are copies, the artifact is the source). `icon.svg` / `icon-192/512.png` are the sticker head on
  an abyss tile. `sanctum.jpg` is the design system's Sanctum wallpaper (scaled to 1600px) behind the home welcome.
- **Setting**: the Sanctum, lil tulu's candlelit study, where he navigates dreams (the generated images). Pages have
  realm names, the plain name stays as `title`/`aria-label`: Sanctum (Home), Rituals (Projects), Familiars (Characters),
  Vistas (Wallpapers), Incantations (Prompts), Dream log (All runs). Copy follows the voice guide: "mortal", ellipses,
  lowercase "lil tulu".
- Motion: `tulu-bob` on the mascot; everything stops under `prefers-reduced-motion`.
