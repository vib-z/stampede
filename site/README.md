# stampede site

[The landing page](index.html) is one page, laid out after the brand guide's Identity 0.2 ([brand/GUIDE.md](brand/GUIDE.md)):

1. A floating pill nav: the lockup, four links, the theme switch and a GitHub button with the star count.
2. The hero: the Open gate mark, a Herdr plugin badge linking to the Rex preview, the heading with its painted second line, one paragraph, Get started, and the install command with a copy button.
3. The job demo: one stampede job in Herdr with Claude Code, Codex and Cursor, drawn in HTML (`assets/demo.js`, `assets/demo.css`). Its caption says it is a mock-up and links to [a real Herdr walkthrough](../docs/GUIDE.md#use-one-job-start-to-finish).
4. How it works: a bento of eight cards, each a lead phrase over one piece of product UI.
5. The foundation: Herdr by default, Rex when you ask, one line on `stampede dashboard` and Faceplate, and four short points.
6. The last card: five command lines, a link to the install guide, and a button that copies a prompt that installs stampede for you.
7. The footer: the credit to vib-z with links to faceplate, tremor and herdr-layouts, then the footer links.

Agent chips group workers by availability. Each backend tile uses its product mark, and the phone examples use the Moshi icon. The roster puts the task below the worker name on narrow screens.

## Screen brief

The link below the job demo opens [a local recording editor](screen/index.html). It runs separately from the landing page. Choose a short clip, check up to four frames and save a file to start a job. See [the walkthrough](../docs/GUIDE.md#start-with-a-screen-recording) for privacy and version requirements.

## Product Hunt discussion

The discussion link is off. It sits inside an HTML comment in [index.html](index.html), so visitors see the plugin badge alone. The page makes no request to Product Hunt.

After the launch is public, check the maker and the product website on the post. Copy the link to that exact discussion. In a reviewed change, replace `POST_URL` with the verified address and remove the comment markers around that anchor. Update [the site test](../tests/test_site.py) to expect the public address. Never guess a link from the product name.

The two links share a row above the headline and wrap on small screens. Below 360 px the navigation keeps the GitHub icon and its accessible name, and the install command can wrap.

## Theme

Two states, light and dark. The page follows the system by default. The nav switch sets an explicit choice and remembers it when browser storage is available. A host page can force a theme by setting `data-theme` to `light` or `dark` on the html element before the page script runs. Without JavaScript the page follows the system and the switch stays hidden. The job demo is dark in both.

## Copy buttons

The install command copies `herdr plugin install vib-z/stampede`, and a line under it says to run it in a terminal with Herdr open. The last card's button copies an install prompt for Claude Code, Codex or Cursor. If the clipboard is refused, a panel opens with the prompt selected as text, with a Copy retry and a Close button; Escape closes it.

## Motion

The Open gate mark plays the brand's 2400 ms run on load, and again on hover, tap or a copy. The hero rises in after the cells land. Cards rise once as they come into view. The job demo plays its timeline while it is in view and pauses when it leaves or the tab is hidden. A Pause demo button under it stops and resumes it. Reduced motion stops all of it, and the demo shows its last frame.

## The demo as frames

`render(t)` in `assets/demo.js` draws the demo at any second, so the README GIF and the launch images are captured from the page, never drawn twice:

- `?demo-t=16.7` draws one moment and stops, with its fade-ins off.
- `window.__demo.seek(t)` does the same from a script, and `__demo.duration` is the loop's length.

To record `assets/demo.gif`, open `?demo-t=0` at 1440 by 900 and twice the pixel density, give `.demo-frame` square corners, screenshot `.job-demo` at every 0.125 seconds, and encode at 8 fps with ffmpeg (a 128-colour palette, Bayer dither) at 1120 px wide.

## Run locally

From the repository root:

```sh
python3 -m http.server 8855 --bind 127.0.0.1
```

Open `http://127.0.0.1:8855/site/`.

## The film

The page no longer plays the film. Its player (`assets/motion.js`, `assets/motion.css`, `assets/motion/`) and its sources in `film/` stay as they are until the owner re-cuts it: [the film build instructions](../film/README.md).

## Deploys

A push to main that changes anything in site/ publishes the page through the Pages workflow.

## Brand assets

Favicons and social images live in `site/brand/`, supplied by the brand kit. Include that directory alongside `index.html` when serving the complete site. The hero mark's run comes from the kit's [hero mark styles](assets/hero-mark/hero-mark.css). The scenes in `assets/scenes/` are copies of the kit's paintings ([sources](brand/imagery/sources.json)). The page uses three, the brand's limit: the valley (the painted heading and the last card), the mountains (the gate card) and the outer world (the job-folder card). [Agent marks](assets/logos/SOURCES.md), [Geist](assets/fonts/Geist-OFL.txt), [Geist Mono](assets/fonts/GeistMono-OFL.txt) and the [rendering library](assets/vendor/README.md) retain their own rights and licences.

## References and credits

These ideas were rebuilt here in plain CSS and JavaScript. No source code from them is included.

- [axel.md](https://axel.md): the page's shape, a floating pill nav with a star count, a two-line hero with a coloured second line, an install pill, a dark demo frame, bento cards and a closing card. No code or assets.
- [Linear](https://linear.app): the calm composition, the type scale and the pill controls. No code or assets.
- The GitHub mark belongs to GitHub and links to the repository under GitHub's logo guidelines.
