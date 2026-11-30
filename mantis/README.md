# Mantis (BrandAid)

A product support platform built for the PClub UIET Chandigarh hackathon. Brands publish products, manuals and troubleshooting guides. Customers can search the catalog, open support materials and use guided chat as a guest or with an account.

## Run locally

Use Python 3.11+ and Node.js 22.13+.

In the first terminal, start the API from the repository root. The seed command is optional and adds one fictional demo product.

```sh
cd mantis/backend
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python seed.py
python main.py
```

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` to activate the environment.

Start the two React apps in separate terminals from the repository root.

```sh
cd mantis/frontend
npm ci
npm run dev
```

```sh
cd mantis/company-ui
npm ci
npm run dev
```

| Service | Address |
| --- | --- |
| Customer catalog | http://localhost:5173 |
| Company portal | http://localhost:5174 |
| API reference | http://localhost:8000/docs |

## Try the demo

1. Open **SoundLeaf Mini** in the customer catalog. Choose **Bluetooth pairing** and answer the on-screen questions to reach an outcome with a manual reference.
2. Select **New chat** and ask about **low volume**. The assistant shows matching excerpts with a link to the relevant PDF page.
3. Sign in to the company portal with `demo@mantis.example.com` and `MantisDemo2026!` on a locally seeded database. Open **Materials & diagnostics** to review the demo guide or publish a new one. Keep this seeded account on local demo installations.

## Publish your own support content

1. Register a company and create a product. You can later edit or delete it from the dashboard.
2. Open **Materials & diagnostics**, then upload PDFs, images or videos, or save HTTP(S) support links. Files have a 25 MB limit and each batch has a 50 MB limit.
3. Enter a symptom using words a customer would use. Adapt the JSON template in the editor or generate a draft using Gemini. Each question needs at least two choices. Each outcome needs a diagnosis, an action and a manual reference.
4. Review the draft and select **Publish**. Published symptoms appear as buttons in the customer chat. **Revise as draft** creates a new version when saved, and **Archive** removes a guide from new chats.

Manual search uses local keyword matching on the first 200 pages of text-based PDFs. Scanned manuals need a text layer for search. Links, images and videos appear as customer resources. SQLite stores accounts, products, guides and chat turns, and uploaded files live in the API's upload directory.

## Optional settings

Copy `backend/.env.example` to `backend/.env` from the `mantis` directory to customize the API.

- Set `GEMINI_API_KEY` and optionally `GEMINI_MODEL` for draft generation and conversational answers based on manual excerpts. The demo, authored trees and manual search run without a key. Get a key at [Google AI Studio](https://aistudio.google.com/app/apikey).
- Set a long, random `SECRET_KEY` to keep signed sessions valid across API restarts. The default creates a fresh secret at startup.
- Set `DATABASE_URL`, `UPLOADS_DIR` and `CORS_ORIGINS` to customize storage and allowed browser origins. Set `VITE_API_URL` in either React app and `VITE_CUSTOMER_URL` in the company app to change their service URLs.
- Both React apps support `npm run build` and `npm run lint`. Configure an SPA fallback to `index.html` when hosting their builds.

## Team

- **Tanuj** — Backend and AI assistant
- **Nikhil** — Company UI and database
- **Yatin** — Frontend and user experience
