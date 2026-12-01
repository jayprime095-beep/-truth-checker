# Truth Checker MVP — Stage 1 frontend foundation

This project preserves the existing v10 browser prototype and separates its HTML, CSS, and JavaScript so it can be developed and integrated with a backend.

## Requirements
- Node.js 20.19+ or 22.12+ recommended
- npm

## Run locally
1. Open a terminal in this folder.
2. Install dependencies: `npm install`
3. Copy `.env.example` to `.env` (Windows PowerShell: `Copy-Item .env.example .env`; macOS/Linux: `cp .env.example .env`).
4. Start the development server: `npm run dev`
5. Open the local URL printed by Vite (usually `http://localhost:5173`).

## Build check
Run `npm run build`. Vite writes the production frontend to `dist/`.

## Current stage status
- Existing v10 interface and browser prototype logic are retained.
- CSS and JavaScript are separated into `src/`.
- `src/api.js` provides a reusable HTTP client for the FastAPI backend.
- `VITE_API_BASE_URL` configures the backend URL.
- The current prototype still uses browser `localStorage` for its demo records. No live backend, authentication, Gemini, OpenCV, OCR, or real notifications are connected yet.

## Security rules
- Never place Gemini, Supabase service-role, or other private keys in frontend code or any `VITE_*` variable.
- Do not upload real identity documents or sensitive business records to this prototype.
- Backend validation and authorization must be implemented before production use.

## Source preservation
The original `truth_checkers_demo_v10.html` is retained in this folder as the untouched reference copy.
