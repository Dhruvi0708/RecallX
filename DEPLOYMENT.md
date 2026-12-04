# Website deployment

RecallX's multi-page official website lives in `website/` and is configured for Vercel. The existing GitHub Pages site remains available separately; this repository does not claim a Vercel deployment or production domain until one is connected and verified.

## Deploy with Vercel

1. Import `Dhruvi0708/RecallX` into Vercel.
2. Set the project root to the repository root (not `website/`).
3. Use the included `vercel.json`: build command `npm run website:build`, output directory `dist-website`, install command `npm ci`.
4. Deploy the preview, open all routes listed below, then promote it to production and add a custom domain if desired.

The site has no required environment variables. `/api/releases/latest` reads the public GitHub Releases API at request time; it does not require a token. The response only links assets that exist on an actual latest release. `/robots.txt` and `/sitemap.xml` use the incoming deployment host, so previews do not advertise an invented canonical domain. Configure the production domain in Vercel before search-engine submission.

## Routes to verify

- `/`, `/features`, `/download`, `/demo`, `/docs`, `/roadmap`, `/changelog`, `/privacy`, `/contribute`
- `/api/releases/latest`, `/robots.txt`, `/sitemap.xml`

The demo is explicitly simulated and uses bundled sample records. It does not read local files or call the desktop app. Confirm keyboard navigation, narrow mobile layout, and the simulated-demo label before launch. The download page should show an unavailable state until GitHub has real release assets.

## Local preview

```sh
npm ci
npm run website:build
npm run website:dev
```

Vite's development server is for visual review. Vercel's functions and rewrites are exercised on a Vercel preview deployment.
