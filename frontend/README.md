# Storybeam Frontend

React 18 + TypeScript + Vite + Tailwind frontend for the Storybeam video generation platform.

## Quick start

```bash
cd frontend
npm ci
npm run dev        # http://localhost:5173  (proxies /api and /tasks → :8080)
```

Open http://localhost:5173 in your browser.
Enter your API key in the gate dialog (stored in localStorage as `storybeam_api_key`).

## Scripts

| Command              | Description                                  |
|----------------------|----------------------------------------------|
| `npm run dev`        | Vite dev server on :5173, HMR enabled        |
| `npm run build`      | TypeScript check + Vite build → `../resource/public` |
| `npm run preview`    | Preview the production build locally         |
| `npm run typecheck`  | Run `tsc --noEmit` without building          |

## Build output

`npm run build` compiles into `../resource/public` (i.e. `storybeam/resource/public/`).
FastAPI's static-file mount serves that directory, so after a build the app is
available at the root of the API server without a separate dev server.

## Proxy

The Vite dev server proxies two prefixes to the FastAPI backend at `:8080`:

| Prefix   | Target                  |
|----------|-------------------------|
| `/api`   | http://127.0.0.1:8080   |
| `/tasks` | http://127.0.0.1:8080   |

No CORS or auth changes are needed in development.

## Auth

Set `storybeam_api_key` in `localStorage` or enter it in the API-key gate dialog.
Every request sends it as the `X-Api-Key` header.
A 401 response from any endpoint re-opens the gate automatically.

## Stack

- **React 18** + **TypeScript 5.5** (strict)
- **Vite 5** (bundler, dev server, proxy)
- **Tailwind CSS 3** (dark-default, CSS-variable design tokens)
- **shadcn/ui-style components** (cva + clsx + tailwind-merge, no Radix dep)
- **TanStack Query 5** (async state, polling, mutations)
- **react-router-dom 6** (BrowserRouter, nested routes, Outlet)
- **react-i18next 14** + **i18next-http-backend** (en/ru, lazy loaded from /i18n/)
- **@tabler/icons-react 3** (icon set)

## Extending components

All UI primitives live in `src/components/ui/`.
They are plain CVA-based components — no Radix UI peer dependency.
If you want Radix accessibility primitives later, install `@radix-ui/*` packages
and swap implementations without changing import paths.

## i18n

Locale JSON files: `frontend/public/i18n/en.json` and `frontend/public/i18n/ru.json`.
They are copied into `resource/public/i18n/` by the build.
Language is persisted to `localStorage` under `storybeam_lang`.
Add a new language by:
1. Adding a JSON file in `frontend/public/i18n/<code>.json`
2. Adding the code to `supportedLngs` in `src/lib/i18n.ts`
3. Adding a button in the `LANGUAGES` array in `src/components/Layout.tsx`
