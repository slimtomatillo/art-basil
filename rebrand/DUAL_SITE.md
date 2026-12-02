# Running Art Basil and Peach Tart at the same time

Status: **live at peachtart.com** (findable: `noindex` is off and the build writes `robots.txt` and `sitemap.xml`; set `"noindex": true` in `brands/peachtart.json` to hide it again). Nothing here touches `docs/` or the Art Basil site.

## How it works

- `docs/` stays the one source for the site. `python build_brand.py peachtart` reads `brands/peachtart.json` and writes a re-branded copy to `dist/peachtart/` (ignored by git): new name, domain, storage keys, footer line, logo, favicon and share image.
- While `"noindex": true`, the copy has a noindex tag and header so search engines skip it. With it `false` the copy is findable and gets a `robots.txt` and a `sitemap.xml` (built from `site_url`).
- The build fails if "Art Basil", "Art Basel" or "artbasil" is left anywhere in the copy (the contact email is kept on purpose, see below).
- `wrangler.jsonc` publishes `dist/peachtart/` as a Cloudflare Worker with static assets. `.github/workflows/deploy-peachtart.yml` builds and deploys after pushes to `main` that touch the site and after each daily scrape. It does nothing until the `CLOUDFLARE_API_TOKEN` secret exists.
- Both sites read event data from the same place (`raw.githubusercontent.com/.../main/`), so they always agree.

## What is shared on purpose, for now

- **Contact email and Web3Forms key:** Peach Tart has its own: `hello@peachtart.com` (Cloudflare Email Routing, forwards to Alex's Gmail) and its own Web3Forms key, both set in `brands/peachtart.json`. Art Basil keeps `info.artbasil@gmail.com` and its key.
- **Google Analytics:** same measurement ID, so both sites report into one property.
- **GitHub repo name** stays `art-basil`.

## To go live (needs you)

1. Cloudflare account. Create an API token (Workers edit), and add `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID` as GitHub repo secrets.
2. Try it first without the domain: `npm i -g wrangler`, `python build_brand.py peachtart`, `wrangler deploy` (or run the workflow by hand). It appears at `peach-tart.<subdomain>.workers.dev`.
3. Put `peachtart.com` on Cloudflare DNS (change the nameservers at the registrar, or transfer it). Then uncomment `routes` in `wrangler.jsonc` and deploy again.
4. When ready for visitors, set `noindex` to false, and decide what happens to artbasil.info (keep, or redirect to the new domain; the redirect needs that domain on Cloudflare too).

## Merging this branch

Merging adds files outside `docs/` only, so the Art Basil site does not change. Per `CLAUDE.md`, a visitor-facing What's new entry goes in the PR that makes Peach Tart public, not this one.
