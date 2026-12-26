# The redesigned website

This is a new one-page website for stampede, built from scratch in December 2026. It is not live. The live website is in [site/](../site/README.md).

A herd of zebras acts out one job. It starts with your request, stops at a road crossing until you say yes, and ends with one report.

## See it

You need [Node.js](https://nodejs.org) 22.19 or later. Run these lines in this folder.

```bash
npm ci
npm run build
npm run preview
```

`npm run build` writes the finished page to `dist/`, which git ignores. It needs no browser and no network.
`npm run preview` prints the page's address on your computer. To choose the address yourself, set `HOST` and `PORT`.

The bar at the top can hold a switch between this website and another version of it. Give the build the address of that version:

```bash
V1_URL=https://example.com/ npm run build
```

A relative address such as `../v1/` works too. A wrong address stops the build, and without one there is no switch.

To build into another folder, run `npm run build -- <folder>`. The build empties that folder first, so it takes only a new one, an empty one or an earlier build.

The page has two versions. The moving one draws with WebGL, a browser's way to use the graphics chip.
The still one has the same words and drawn pictures. People get it when they turn motion off, use a forced-colour mode, have a very low or very small window, or have no WebGL or JavaScript.
It also takes over when someone sets wider spacing or another font, or when the browser translates the page.

## Change it

| To change | Edit |
|---|---|
| the words | `src/index.html` |
| the colours, type and layout | `src/style.css` |
| how the bar and its menu behave | `src/js/bar.js` |
| the switch, the eyes in the bar and the widths where the menu starts | `scripts/build.mjs` |
| the pictures of the AI apps | `src/assets/apps/` |
| the zebras, the herd and the stripes | `src/js/zebra.js`, `src/js/herd.js` and `src/js/field.js` |
| what happens at each point of the scroll | `src/js/scenes.js` and `src/js/main.js` |

After a change to the drawings, run `npm run stills`. It draws the still pictures and the share picture again, with Google Chrome.
If `cwebp` is installed, the pictures come out smaller.

Leave the files in `src/vendor/` as they are. They are the ScrollCraft engine, and `npm run check` fails if they change.

## Check it

Run `npm run check` after a build. It tests the page twice, with the switch and without it.
That takes about 15 minutes, and needs Google Chrome and a real graphics chip. It writes its numbers to `checks/results.json`, which git ignores.

| Check | It fails when |
|---|---|
| Files | a file has a long dash, a path from your computer or the version name of an AI |
| Words | the page has under 250 or over 400 words, the bar and its menu over 25, a sentence over 14 words, an average over 9, a reading grade over 5, or a trade word from its list |
| Engine | a ScrollCraft file or its copyright line has changed |
| No JavaScript | a word, a link or a picture is missing without JavaScript |
| Console | there is an error, a warning, a failed request, a cookie or a request to another server |
| Access | axe finds a fault, a button is too small to tap, or you cannot see where the Tab key is |
| Layout | the page scrolls sideways, or words are cut, covered or off the screen, at 14 sizes |
| First screen | the main heading is not whole on the first screen at 15 sizes, or a low window makes the page longer than 16 screens |
| One thing at a time | the words of two parts show together at any point of the scroll, the screen is empty, or nothing answers a press on Yes |
| AI apps | one of the eight pictures is missing, small, late, changed or without its name, or a helper's box names an app that cannot be a helper |
| Links out | a star or the Stompy button does not open its exact address in a new tab at the first press |
| The bar | something in it overlaps, is cut off, moves or is under 44 pixels at any width from 320 to 1920, two of its looks are the same, or it names the wrong part of the page |
| The menu | it does not open or close by finger, mouse and keyboard, takes over 0.3 seconds, lets go of the page behind it, or comes back over the last links when JavaScript is off |
| The line to copy | the clipboard does not hold exactly that line |
| The switch | it does not lead to the other version and back, it is there without an address, or a wrong address does not stop the build |
| Contrast | letters are too close in brightness to the picture behind them, at any point of the scroll |
| Speed | Lighthouse gives under 90 for performance or under 95 for accessibility, the main content takes over 2.5 seconds, the page jumps while it loads, or the first load is over 1 MB |
| Smoothness | the scroll runs under 58 frames a second on a wide screen, or under 50 on a phone screen with a slowed processor |

`npm run check:broken` tests the tests. It breaks a copy of the page in 112 ways, and each one has to be found.

## Before it goes live

- Put the full web address of `share.png` in `og:image` in `src/index.html`. Some apps do not accept a short link there.
- The [workflow that publishes the website](../.github/workflows/pages.yml) uploads `site/` as it is. This folder needs a build first.
- To keep the switch, that build needs `V1_URL` with the public address of the other version. The other version needs a switch of its own to lead back here.

## Credits and licences

- [ScrollCraft](https://github.com/nateherkai/scroll-craft) by Nate Herk, at commit `e957985`, moves the page. MIT licence.
- [Geist and Geist Mono](https://github.com/vercel/geist-font) are the typefaces. SIL Open Font License 1.1.
- The pictures of the AI apps come from the icon set of [Herdr](https://herdr.dev) and from [Lobe Icons](https://github.com/lobehub/lobe-icons), MIT licence. The names and pictures belong to their owners.
- GitHub's mark comes from [Octicons](https://github.com/primer/octicons), GitHub's own icon set. MIT licence. The mark belongs to GitHub.
- All these licences are in `src/licences.txt`, and the page ships that file.
- The tools in `package.json` build and test the page. None of them is part of it.
- The [project licence](../LICENSE) covers the code. The name and the logo stay with the project. See the [brand credits](../site/brand/CREDITS.md).
