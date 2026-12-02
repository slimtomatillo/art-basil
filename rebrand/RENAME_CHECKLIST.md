# Rename checklist: Art Basil → Peach Tart

Status: **Peach Tart is live at peachtart.com next to Art Basil** (see `DUAL_SITE.md`). This checklist is for fully switching over, meaning retiring the Art Basil name and domain. That has not started and waits for Alex's go. Counts come from a grep of the repo on 2026-12-01 (`docs/data/` excluded, since the name isn't in event data).

Because merging to `main` deploys live, do all of it on one branch and merge once, the same day the domain switches.

## 0. Before anything

- [x] Name picked; `peachtart.com` bought 2026-12-01 (`peachtart.art` is free).
- [ ] Also check "Peach Tart" in classes 9, 35, 41, 42 and for common-law use (bakeries and restaurants are fine in class 43; apps, listings and events are the ones that matter).
- [ ] Decide: buy `peachtart.art` too (cheap, blocks look-alikes).
- [ ] Pick name story and logo (`BRAND-peach-tart.md`, `logo-sketches.html`).

## 1. Domain and hosting (the part that can break links)

> Peach Tart is already served by a Cloudflare Worker at peachtart.com (see `DUAL_SITE.md`), so the GitHub Pages items below are superseded. Left to do here: redirect the old domain, tidy the analytics hosts, and use Search Console's change of address.

GitHub Pages serves **one** custom domain per repo, so the old domain can't just point at the same site.

- [ ] Set `CNAME` and `docs/CNAME` (both exist, both say `artbasil.info`) to `peachtart.com`.
- [ ] Add DNS for `peachtart.com` (apex A records and `www` CNAME to GitHub Pages), enable HTTPS in repo settings.
- [ ] Keep `artbasil.info` registered and redirecting. Easiest: registrar-level URL forwarding (301, path preserved if offered). Fallback: a tiny second Pages repo whose 404 and index redirect to the same path on the new domain.
- [ ] Update every `https://artbasil.info/...` (72 mentions: canonical, `og:url`, `og:image`, sitemap/robots if any) to `https://peachtart.com/...`.
- [ ] `docs/analytics.js`: `LIVE_HOSTS` lists `artbasil.info` and `www.artbasil.info`. Add the new hosts (keep the old ones until the redirect is confirmed) so analytics doesn't count the live site as a dev host. `tests/analytics.test.js` has 6 references.
- [ ] Search Console: add the new property, submit sitemap, use "Change of address" from the old one.
- [ ] Set a calendar reminder to keep the old domain renewed for at least 2 years.

## 2. Repo and code

- [ ] GitHub repo `slimtomatillo/art-basil` → rename to `peach-tart` (18 mentions, including `docs/index.html:34`, which fetches data from `raw.githubusercontent.com/slimtomatillo/art-basil/main/`). GitHub redirects old repo URLs, but update the references anyway and check the daily scrape workflow still pushes. Optional and can follow the launch.
- [ ] Page titles, meta descriptions, `og:site_name`, `og:title`, `og:image:alt`, logo `alt` text: about 11–13 hits in each of the ~35 HTML pages under `docs/` (index, whats-new, tags, add_event, 404, and `index.html` + `venues.html` for each of the 7 regions). A scripted find-and-replace gets these, then review the diff.
- [ ] `docs/siteFooter.js:11`: the "isn't affiliated with Art Basel" disclaimer. Replace with a plain independence line ("Peach Tart is an independent guide and isn't endorsed by any of the venues listed.") and drop Art Basel.
- [ ] Possessive and sentence uses ("Basil is", "Art Basil supports"): 37 hits of "Basil is …" in docs. Do these by hand rather than blind replace.
- [ ] `docs/feedback.js`, `docs/web3forms.js`, `docs/calendarLinks.js`, `docs/regionPicker.js`, `docs/cursorFx.js`, `docs/whatsNew.js`, `docs/notify.js`: subject lines, "from name" (`Art Basil website`), comments.
- [ ] `geocode_venues.py`: one mention (probably a User-Agent; check it).
- [ ] Tests: `tests/analytics.test.js`, `tests/web3forms.test.js`, `tests/calendarLinks.test.js`. Update expected strings, then run both suites from `CLAUDE.md`.
- [ ] Global name `artBasilAnalytics` in `docs/analytics.js` → `peachTartAnalytics` (and tests).

## 3. Visitor data stored in the browser

- [ ] localStorage keys `artbasil.homeView`, `artbasil.fx`, `artbasil.calendar` (and any others from `grep "artbasil\."`). Browser storage is per-origin, so visitors coming through the redirect to `peachtart.com` start fresh whatever we do; they just lose their saved region, cursor effect and calendar choice once. Rename the keys to `peachtart.*` for tidiness. Not worth building a migration, but say so in the What's new entry.
- [ ] `artbasil.atlassian` is not a storage key. Check what it is before replacing.

## 4. Email and forms

- [ ] `info.artbasil@gmail.com` (17 mentions, in `docs/web3forms.js`, docs, tests). Create a Peach Tart address (a Gmail like `hello.peachtart@gmail.com` or a mailbox on the new domain), and forward the old one to it.
- [ ] Web3Forms: the public access key in `docs/web3forms.js:22` is tied to the old address. Create a new key for the new address (this is a shared secret-by-design key, but still: ask Alex before generating one) and update the key plus the fallback email.
- [ ] Update the From name `Art Basil website` and subject prefixes.

## 5. Brand assets (`docs/images/`)

Final art is drawn: see `rebrand/assets/` (outlined lettering, no font needed).
- [ ] `docs/images/logo.svg` and `logo.png` ← `assets/logo-oneline-black-underline.*` (chosen for now; the build does this; `logo-oneline-black.*` is the plain version), with `logo-framed.*` and `logo-swipe.*` kept for later. Check the header `<img>` height and the `alt` text.
- [ ] `favicon.svg`, `favicon.ico`, `apple-touch-icon.png` ← `assets/favicon.svg`, `favicon.ico`, `apple-touch-icon.png`.
- [ ] `og-image.png` ← `assets/og-image.png`.
- [ ] Check the region pickers and any inline images that embed the old logo.

## 6. Docs

- [ ] `BRAND.md`: replace with the approved `BRAND-peach-tart.md`.
- [ ] `README.md`, `VISION.md`, `BUSINESS_PLAN.md` (7 mentions), `OPERATIONS.md`, `ADDING_A_REGION.md`, `SUBMISSIONS.md`, `CLAUDE.md`, `docs/JS_REFACTOR_README.md`: replace the name; check that links to the repo and domain still resolve.
- [ ] Per `CLAUDE.md`, add a **What's new** entry in the same PR: something like "Art Basil is now Peach Tart. Same free guide to art near you, with a new name, a new look, and a new address (the old one still works)." Put it at the top of `docs/data/whats_new.json`, no ticket numbers, and run `node --test tests/whatsNew.test.js`.

## 7. Outside the repo (Alex)

- [ ] PayPal.Me link and any donation or tip page names.
- [ ] Instagram, social handles (check `@peachtart` and variants are free before announcing).
- [ ] Google Business or Search Console, Web3Forms dashboard, analytics dashboard property names.
- [ ] Jira project/board names and the Atlassian site, if they use the old name (internal, low priority).
- [ ] Anyone who links to the site (venues, press, directories): send a short note with the new URL.

## 8. Launch day order

1. Merge the rename branch only when DNS for `peachtart.com` is ready and HTTPS is issued.
2. Flip `CNAME`, deploy, confirm `https://peachtart.com` loads and data fetch works.
3. Switch the old domain's forwarding on.
4. Spot-check: home, one city page, a venue page, 404, add-event form (send a test), feedback form, share preview in a link-checker, calendar links.
5. Confirm the next scheduled scrape still commits to `main`.

## Rough size

About 280 text edits across ~45 files, mostly mechanical (a scripted replace plus review), then the logo, favicon and share image, which are the real design work, and the domain and email setup, which is the real risk. Code and docs: a day. Assets: depends on logo choice. DNS and redirects: an afternoon, plus waiting for HTTPS to issue.
