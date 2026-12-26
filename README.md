# inkindstandard.org

Prepared by In-Kind Standard · Citizen-prepared working draft · Not legal advice

This repository holds the source of the website of In-Kind Standard, https://inkindstandard.org. In the project's own words: "In-Kind Standard is a nonpartisan, educational project. It gives communities and their local governments free model documents, plain explanations and public records about large projects, so that they can decide knowing the facts: what they could gain, and what it could cost them. The plan is to do this in every state and for 18 kinds of project. So far, three states and three kinds are published. No date is set for the rest, which has no funding yet, and parts of it may not go ahead. The project's public pages show what a community could receive in all three states, for all three kinds. Its record of what counties and cities have done covers data centers only. Florida's part is published; Georgia's and South Carolina's parts are still being built, county by county."

Known gaps: no county or city has adopted the model documents, no lawyer has reviewed them, and there is no organization yet.

## What is here

| Folder or file | What it holds |
|---|---|
| `docs/` | The published site: plain HTML and CSS, a script, the fonts, and the files of each release the site hosts. GitHub Pages publishes this folder. |
| `src/` | Each page's text, the one header and footer, the style sheet, the script, the logo, the fonts, and the lists the release pages are made from. |
| `briefs.py` | Makes the briefings, one for each reader, state and kind of project, from `src/briefs/`. |
| `lists.py` | Makes the lists of what a community could receive, from `src/shared/`. |
| `stories.py` | Makes two pages from `src/stories/`. |
| `build.py` | Joins the pages to the header and footer and writes `docs/`. It needs Python 3.10 or later and nothing else. |
| `checks/` | The checks every change must pass before it is published. |
| `tools/` | Helpers: two make a release's lists of documents, one saves the Screen's words, one writes the pages as plain text for anyone reviewing the words. |
| `NOTICE.md`, `LICENSE` | Which license covers what. |

## How the site is built and checked

The site is a small set of plain files. It works without JavaScript, which adds color buttons, some motion and closed disclosures on screen, and has no forms, cookies or analytics; nothing on it is loaded from another host. To build it, run `python3 build.py`. To read it locally, run `python3 build.py --local` and open `local/index.html`.

Every change passes the site's checks before it is published: `python3 build.py --check`, which confirms the published files match the script; `python3 checks/check_site.py`, for links, page structure, required words, color contrast and every hosted file's checksum; and `python3 checks/look_check.py`, which opens each page in a browser at phone and desktop widths and, given axe-core, runs that accessibility checker (the lines at its top say how). New words also pass the Neutrality Test of the project's Political Neutrality Policy (section 3.13) and a second check by an AI tool, in a session that did not draft them. AI tools help build and check this site, and the founder decides what is published.

## Report a problem

To report a mistake or an accessibility barrier, write to contact@inkindstandard.org.

## Licenses

The site's code is under CC0 1.0 (`LICENSE`). The site's own text is under CC BY 4.0. The hosted model documents and guide keep the licenses their release gives them. The name In-Kind Standard and its logo are not licensed. `NOTICE.md` says which license covers which files.

Updated 25 December 2026.

