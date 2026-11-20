# Ph2AI submission site deployment

This package contains the static submission site, the revised 15-slide deck, and a narrated explainer link. The translated-call feature remains under live verification; the page does not claim a successful current call.

## Package contents

- `index.html` and `submission.html`: site and slide-by-slide submission page
- `pitch-deck.pdf` and `pitch-deck.pptx`: revised 15-slide deck
- `images/`: site artwork and slide previews
- `.htaccess`: HTTPS redirect, standard headers, compression, and private-file blocks

The ZIP intentionally excludes call recordings, SSL private keys, certificates, environment files, and development artifacts. Use Hostinger-managed SSL. Never upload a private key into `public_html`.

## Deploy to Hostinger

1. Create or confirm the `ph2ai.shreejientserv.in` subdomain and its document root.
2. Upload `website_ph2ai_deploy.zip` to that document root and extract it there.
3. Confirm `.htaccess`, `index.html`, `submission.html`, both deck files, and `images/` are in the root.
4. Install Hostinger-managed SSL and enable Force HTTPS.
5. Open the site and verify the revised deck PDF, PPTX, slide images, and narrated explainer link.
6. Treat the phone line as a prototype test line. Live translated-call setup is still being verified.

## Before public submission

- The explainer link opens a narrated slide walkthrough hosted by Scrimba. It is not a YouTube or Google Drive upload and contains no live call recording.
- The Exotel dashboard screenshot shows 108 calls while the six-month Calls API query returned 176 records. Keep the scope note in the deck until filters are reconciled.
- The Exotel API reported ₹94.32 in call prices and a ₹5,905.41 balance. Cloud Run and Gemini charges are not included.
