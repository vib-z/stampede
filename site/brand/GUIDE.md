# stampede brand guide

Identity 0.2. Updated 7 December 2026. What changed from 0.1: one painted display line, card and pill shapes, display weight 600, up to three scenes on a page, and an ink primary button. The mark, the wordmark and the fonts are unchanged.

One ask. A team that reports back.

[Open the visual guide](guide.html). [Download the kit](brand-kit.zip).

## One name. One identity.

stampede is always lowercase, even in headings and at the start of a sentence. The name stays plain. The drawn wordmark keeps its full stop.

One ask. A team that reports back.

Open gate is the only logo: three agent cells, two brackets and the original outlined wordmark. Use the full lockup where space allows, and the mark for icons and the hero. Keep the supplied geometry.

## Give the mark room.

Clear space is one wordmark cap-height on all four sides: 0.76 times the lockup height. For the standalone mark, reserve half the bracket height around it.

The lockup is at least 20 px tall, about 153 px wide. The standalone mark is at least 16 px wide; use 32 px or more in interface layouts. Do not add the wordmark to a favicon.

On dark, the original amber full stop is the default. A white full stop is supplied for applications that require one ink. It is the same artwork, not a second identity.

| Form | Minimum | Use |
| --- | --- | --- |
| Lockup | 20 px high | Headers, README, credits |
| Mark | 16 px wide | Favicon; 32 px or more in UI |
| Hero mark | 96 px phone / 124 px desktop | Centred above the title |

**Do:** Use the supplied mark, at its natural proportions, on a quiet neutral ground.

**Avoid:** Stretch, rotate, crop, outline, add effects, redraw the cells or replace the wordmark.

## Quiet by default.

Dark ground is #0A0A0A with #F5F5F5 text. Light ground is #FFFFFF with #0A0A0A text. Every interface grey is neutral. The logo ink itself stays pure black or white.

Amber #FFB547 belongs to the original full stop, the waiting status, the star in the GitHub count and the sweep on a copied command. It does not become a page wash, a heading colour or a general highlight.

Painted colour is the one exception to neutral type. The second line of the hero heading may carry the paint: a gradient sampled from the valley painting (#C27410, #D4572A, #C13F7D, #6F55C8, #3A6FD8) multiplied over the painting itself and clipped to the letters. Use it on one line per page, at display size only, never on body text, links or buttons. On dark, use the lighter set (#F3C36A, #F2915F, #DE8FC4, #A3ACF6, #8EC5FF).

The original animation keeps its waiting amber and success green. Third-party marks keep their own colours. Soft natural colour belongs to the painterly scenery. Use a written label for every product status.

Normal text needs at least 4.5:1 contrast; large text and essential control boundaries need 3:1. Use the control-edge token for an input boundary, not the decorative hairline.

**Do:** Build hierarchy with surface levels, space and text greys.

**Avoid:** Tint the neutral surfaces, use amber as decoration, or paint a second line.

| Role | Light | Dark |
| --- | --- | --- |
| Ground | `#FFFFFF` | `#0A0A0A` |
| Ink | `#0A0A0A` | `#F5F5F5` |
| Text secondary | `#333333` | `#D4D4D4` |
| Text muted | `#666666` | `#A3A3A3` |
| Text quiet | `#757575` | `#8A8A8A` |
| Card | `#F4F4F5` | `#141414` |
| Panel on a card | `#FFFFFF` | `#1B1B1B` |
| Surface 1 | `#FAFAFA` | `#111111` |
| Surface 2 | `#F5F5F5` | `#171717` |
| Surface 3 | `#EEEEEE` | `#1F1F1F` |
| Hairline | `#E5E5E5` | `#262626` |
| Border | `#CCCCCC` | `#383838` |
| Control edge | `#767676` | `#767676` |

## Precise, with a human rhythm.

Use Geist for headings, body and controls. Use Geist Mono for commands, file paths and numeric data. Both fonts are self-hosted. The wordmark remains the supplied JetBrains Mono ExtraBold outlines; never retype it in Geist.

Use weights 400, 500 and 600. Display headings are 600, set tight: -0.05em at 72 px and above, -0.02em at 32 px. Line-height is 0.98 to 1. Body is 15 to 18 px at 1.6 line-height. Keep body measure at or below 680 px.

A section heading is two short lines, both in ink. A card opens with a bold lead phrase in ink and continues in muted grey. The hero's second line may be painted (above). No other gradients, coloured words, bouncing type or decorative uppercase paragraphs.

| Specimen | Token / size | Use |
| --- | --- | --- |
| Aa | Display / 96 px | Hero; 46 px on phones |
| Aa | Heading / 72 px | Major sections; 40 px on phones |
| Aa | Title / 32 px | Section heading |
| Aa | Subtitle / 24 px | Panel heading |
| One ask. A team that reports back. | Body / 16 px | Reading text; line-height 1.6 |
| Read the docs | Label / 14 px | Controls; weight 500 |
| stampede new --file ask.md | Mono / 13 px | Commands and numeric data |
| Asset specifications | Small / 12 px | Supporting labels, never body |

## Space does the organising.

Work on a 4 px base. Use 4, 8, 12, 16, 24, 32, 48, 64 and 96 px. Reserve 64 to 96 px between desktop sections and 40 to 64 px on phones.

At 390 px: four columns with 20 px gutters and 12 px gaps. At 768 px: eight columns with 28 px gutters and 16 px gaps. At 1440 px: twelve columns, a 1200 px content width and 24 px gaps. Text columns stay narrower than image fields.

Use radii 8 and 16 px for small parts, 22 px for a panel inside a card, 32 px for a card or a demo frame, 40 px for the closing card, and full pills for buttons, chips, the nav and the install command. On dark, build depth with neutral surface steps and a single hairline, without drop shadows. Over scenery, use a 95 percent opaque neutral panel with a 36 px backdrop blur; that strong ground protects the words.

Lay out features as a bento: a 12-column grid of cards (spans of 4 to 8 columns, 16 px gaps), each card a lead phrase over one working piece of product UI on a white panel. The nav is one floating frosted pill with the lockup, three or four links, the theme switch and the GitHub button with its star count.

Controls have a target of at least 44 by 44 px and a visible 2 px focus ring, offset 4 px. Keep these rules on desktop as well as on phones.

## Say what happens.

Write in plain, short sentences. Name the action and the result. Use the present tense. Keep the main point first and the next step concrete.

Write stampede in lowercase. Write Claude Code, Codex, Cursor, Herdr and other product names as their makers do. Use simple punctuation and no em or en dashes.

Do not narrate the page. A mock-up says so in its caption, with its date and what it follows; other source and production details stay in credits. Never invent a run, a result, an endorsement or a release claim.

**Do:** One ask. A team that reports back.

**Avoid:** A revolutionary agent orchestration ecosystem.

**Do:** Read the docs.

**Avoid:** Discover the possibilities of seamless productivity.

**Do:** The lead asks before merging.

**Avoid:** Enjoy peace of mind with unprecedented control.

## A quiet world. A sharp foreground.

Keep two separate layers: a painterly atmosphere underneath and crisp product UI above. The scenery carries mood. The UI carries meaning. Logos and agent marks stay on solid neutral fields.

Our worlds are valleys, mountains, lakes, planet surfaces, outer worlds and grassy landscapes. Use soft watercolour, gouache-like washes or the luminous painted-board handling in the selected references. Keep natural colour muted, edges soft and the upper half or one side genuinely quiet.

A product page uses at most three scenes: as the ground of two bento cards and of the closing card. Each card that carries a scene still holds its words in the scene's quiet region and its UI on a solid panel. Low terrain, broad sky and modest detail make room for the foreground.

Light treatment: pale scenery with near-black text on a strong white panel. Dark treatment: retain the painting and flip the panel to near-black with soft white text. Protect the text locally instead of making the entire painting grey.

Keep the original image, exact prompt, references, provider, date and output dimensions in the source record. Record model and seed only when exposed. Inspect native-size detail and all four edges before use. Credit third-party sources and retain their rights statements.

**Do:** Reserve a calm region and mount real UI on a solid or strongly frosted panel.

**Avoid:** Paint lettering or logos into the scenery, use a visible mount, or place text over a busy horizon.

[Six native grounds and prompts](imagery/sources.json). The visual guide shows social, README and launch compositions.

## One entrance. Then still.

Open gate keeps the original 2400 ms run, once on load. Cells enter from behind the left bracket, land in slots 3, 2 and 1, and squash for 80 ms on contact. Do not add a new drop, dust effect or status sequence.

At 640 ms the cells begin their 12 fps scan. At 1140 ms the middle cell holds amber. At 1390 ms the left turns green. From 1890 to 2240 ms the cells return to ink. The mark rests from then on; the dark full stop remains amber.

Reduced motion and data-motion="off" show the static mark immediately. Body text, agent logos and ordinary product branding remain still. Never use the logo run as a progress indicator.

Cards rise 22 px into place once, over 800 ms, as they enter the view. The job demo plays its timeline only while it is in view, and holds its last frame under reduced motion; its frames are drawn from one function of time, so any moment can be captured as a still or a GIF frame.

For ordinary UI, use 100 ms feedback, 150 ms presses and up to 250 ms transitions. The Star CTA has a 120 ms press, 150 ms release and one 600 ms sheen on hover or keyboard focus. Reduced motion removes the sheen and transform.

| Time | Action |
| --- | --- |
| 0 to 500 ms | Cells enter and land |
| 640 ms | Working scan |
| 1140 ms | Middle cell waits |
| 1390 ms | Left cell done |
| 1890 to 2240 ms | Return to ink |
| 2400 ms onward | Rest |

## Respect every maker.

Keep the proportions and geometry of supplied product marks. The landing page uses monochrome marks beside names, with an equal icon box in each row, except where a maker's terms forbid recolouring: Moshi's icon keeps its green glow and padding. Other brand assets use the supplied colours. Use 18 px in landing page chips and tiles. Marks sit where a product is a choice or a place (chips, tiles, a notification, a window title), never inside a sentence or a heading. They identify the tools; they do not form a stampede logo or imply endorsement.

The star and arrows are original stampede interface icons under the code licence. Use one 1.6 px stroke, currentColor and 16, 20 or 24 px canvases. The gold button uses our own star, with no GitHub Invertocat.

Agent names and logos belong to their owners and identify compatible tools. Anthropic owns Claude; OpenAI owns Codex; Anysphere owns Cursor. Grok Bot belongs to xAI and Tailscale belongs to Tailscale. Keep the source links and rights notes with the assets. No Herdr partner lockup is part of this kit.

**Do:** Place an original agent mark on its own neutral field.

**Avoid:** Recolour it to amber, animate it or combine it with Open gate.

## One clear next step.

Get started is the primary action: an ink pill (black on light, white on dark), 52 px tall, with an arrow. Beside it sits the install command in a mono pill with a copy button; a copy sweeps amber once. The GitHub button with its star count lives in the nav. The gold Star CTA stays in the kit for pages that want a star as their only action.

The count is optional. The component fetches the public repository API, caches a valid count for one hour, and hides it on timeout, HTTP error or invalid data. No credentials are sent. Without JavaScript, it remains a working link. Portable previews disable the API request.

The standalone component contains its HTML, CSS and tiny script. The guide uses the same styles and real links. Use the secondary neutral button for ordinary actions. Focus, hover and pressed states are available on the controls below.

Terminal frames use a simple bar, one command area and written status. The job demo is always dark: a window bar, the ask, the lead's pane and its workers' panes, and a gate card. A cell is a neutral square; a status dot always sits beside a label (idle, working, done, blocked, asks you). Keep shell commands copyable and do not add invented output.

## Ready for the next release.

Use the 1200 by 630 px social card for Open Graph and the 1280 by 640 px image for the GitHub repository preview. Keep essential content 64 px inside every edge. The GitHub PNG stays under 1 MB.

The README header uses the static lockup in a light and dark picture element, 320 px wide. Preserve the source aspect ratio and clear space.

For the hero, place hero-mark/component.html directly above the h1. The mark is centred at 124 px wide on desktop and 96 px on phones, with a 32 px or 24 px gap. The original run plays once. Keep the title as real Geist text.

Use the adaptive SVG favicon, ICO fallbacks at 16 and 32 px, a 180 px Apple touch icon, 192 and 512 px app icons, and the maskable 512 px icon. The mark stays inside the maskable central safe circle. Reference the supplied web app manifest.

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="site/brand/lockup-dark.svg">
  <img src="site/brand/lockup-light.svg" alt="stampede" width="320">
</picture>
```

## Use the source files.

Download the whole kit, or take the asset you need. SVGs remain crisp at every size; PNGs are for platforms that need a raster image. Keep the font notices and credits with redistributed assets.

- [Adaptive mark / SVG](mark.svg)
- [Black mark / SVG](mark-light.svg)
- [White mark / SVG](mark-dark.svg)
- [Adaptive lockup / SVG](lockup.svg)
- [Light lockup / SVG](lockup-light.svg)
- [Dark lockup / SVG](lockup-dark.svg)
- [One-ink dark lockup / SVG](lockup-mono-dark.svg)
- [Animated lockup / SVG](lockup-animated.svg)
- [Inline lockup / SVG](lockup.inline.svg)
- [Logo motion / CSS](logo.css)
- [Adaptive favicon / SVG](favicon.svg)
- [Favicon / ICO](favicon.ico)
- [Favicon / 16 px PNG](favicon-16.png)
- [Favicon / 32 px PNG](favicon-32.png)
- [Apple touch / 180 px PNG](apple-touch-icon.png)
- [App icon / 192 px PNG](icon-192.png)
- [App icon / 512 px PNG](icon-512.png)
- [Maskable icon / 512 px PNG](icon-maskable-512.png)
- [Web app manifest](site.webmanifest)
- [Open Graph / 1200 x 630 PNG](og-image.png)
- [GitHub preview / 1280 x 640 PNG](github-social.png)
- [Star CTA / self-contained HTML](cta/component.html)
- [Hero mark / self-contained HTML](hero-mark/component.html)
- [Design tokens / CSS](tokens.css)
- [Guide / Markdown](GUIDE.md)
- [Adaptive one-ink lockup / SVG](lockup-mono.svg)
- [CTA styles / CSS](cta/star.css)
- [Optional star count / JS](cta/star.js)
- [CTA markup / HTML](cta/actions.html)
- [Hero mark / inline SVG](hero-mark/mark.inline.svg)
- [Hero styles / CSS](hero-mark/hero-mark.css)
- [Usage / Markdown](README.md)
- [Credits / Markdown](CREDITS.md)
- [Image prompts and provenance / JSON](imagery/sources.json)
- [Valley / native WebP](imagery/valley.webp)
- [Mountains / native WebP](imagery/mountains.webp)
- [Lake / native WebP](imagery/lake.webp)
- [Planet surface / native WebP](imagery/planet-surface.webp)
- [Outer world / native WebP](imagery/outer-world.webp)
- [Grassland / native WebP](imagery/grassland.webp)
- [Claude / original SVG](agents/claude.svg)
- [Codex / original SVG](agents/codex.svg)
- [Cursor / original SVG](agents/cursor.svg)
- [Grok Bot / original SVG](agents/grokbot.svg)
- [Tailscale / original SVG](agents/tailscale.svg)
- [Geist / WOFF2](fonts/geist-latin.woff2)
- [Geist Mono / WOFF2](fonts/geist-mono-latin.woff2)
- [Geist font notice](fonts/Geist-OFL.txt)
- [Geist Mono font notice](fonts/GeistMono-OFL.txt)
- [Wordmark font notice](fonts/JetBrainsMono-OFL.txt)

## Names and sources matter.

The code licence does not grant rights to the stampede name or marks. Use the supplied assets to identify or link to stampede. Do not alter them, imply endorsement, use the name as your own product name or put it on merchandise without permission.

The Open gate geometry and animation come from the supplied stampede brand kit. Only the resting ink changed to pure black and white; the dark amber full stop remains the default. The wordmark uses JetBrains Mono 2.304 ExtraBold outlines. Geist and Geist Mono serve the interface. These fonts carry the SIL Open Font License 1.1.

Linear is the primary reference for calm composition, type and motion. Vercel and Geist inform the guide structure. No source code, screenshots, marks or artwork from either brand are included.

Third-party agent marks retain their owners' rights. See the credits for the exact source URLs, font notices and image provenance.
