# Ph2AI submission site deployment

This package contains the redesigned static site, a narrated demo MP4, and the 15-slide Startup Buildathon deck in editable PowerPoint and PDF formats. The video uses a female Indian English neural voice, motion graphics and short excerpts from the supplied assistant and translated-call recordings.

## Package contents

- `index.html` and `submission.html`: site and submission dossier
- `Ph2AI_Buildathon_Demo.mp4`: narrated demo with the English assistant greeting and English/French call excerpts
- `Ph2AI_Buildathon_Redesigned.pptx` and `.pdf`: redesigned 15-slide deck
- `images/`: generated hero artwork and slide previews
- `.htaccess`: HTTPS redirect, standard headers, compression, and private-file blocks

The ZIP excludes the raw call recordings, SSL private keys, certificates, environment files and development artifacts. YouTube and public Drive links were not created.

## Deploy to Hostinger

1. Confirm the `ph2ai.shreejientserv.in` subdomain and document root.
2. Upload `website_ph2ai_deploy.zip` to that document root and extract it there.
3. Confirm `.htaccess`, both HTML pages, the MP4, the redesigned PPTX/PDF and `images/` are in the root.
4. Install Hostinger-managed SSL and enable Force HTTPS.
5. Verify the video player and both deck downloads.
6. Treat the phone line as a prototype test line; availability may vary.

## Evidence and limitations

- The founder confirms that the inbound assistant and English–French translated-call flows worked in the supplied recordings. The latest relevant Exotel record shows both translation legs completed and 181 seconds connected.
- Nov 20, 2026 (Asia/Kolkata), Google Cloud Billing reported ₹522.35 in actual cost across the project (before credits); Exotel Calls API reported ₹56.32.
- The 56 Exotel records show 9,425 connected seconds (157.1 minutes) using ConversationDuration, the time both call parties were connected. Combined observed cost was ₹578.67, or ₹3.68 per connected minute.
- This is an early prototype baseline using extra compute to keep latency low, not a steady-state tariff. Optimization opportunities include deterministic services where feasible, right-sized compute, scale, and a lower-cost 1800 access route. Potential payer model: government campaigns/services, SME business calls, and optional user-paid AI assistance. These are proposed paths, not validated revenue.
