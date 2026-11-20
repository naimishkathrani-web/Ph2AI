# Hostinger Deployment Guide: ph2ai.shreejientserv.in

This guide walks you through deploying the **Ph2AI** evaluation portal and live telephony prototype showcase to **Hostinger** under the subdomain **`ph2ai.shreejientserv.in`**.

---

## Package Overview

Everything in `website/` is pre-configured and production-ready:
```
website/
├── index.html                 # Official Google Buildathon themed portal, audio player, dialing guide
├── submission.html            # Dedicated Single-Page Buildathon Submission Deck with 8 slides
├── pitch-deck.pdf             # Official Clean Buildathon pitch deck PDF (450 KB)
├── pitch-deck.pptx            # Official Clean PowerPoint deck (.pptx)
├── .htaccess                  # Apache config: HTTPS redirect, HSTS, Gzip compression, Security Headers, MIME types
├── audio/                     # Real call recordings embedded for instant playback
│   ├── call_demo_assistant.mp3
│   ├── call_demo_translation_french.aac
│   └── call_demo_translation_gujarati.aac
├── images/
│   ├── buildathon_header_bg.png
│   └── slides/                # High-res 1920x1080 renders of Slides 1-8
│       ├── slide_1.png ... slide_8.png
├── ssl/                       # SSL certificate pack
│   ├── ph2ai.crt              # X.509 Certificate (valid for 2 years)
│   ├── ph2ai.key              # Private Key (RSA 2048-bit)
│   ├── ph2ai.csr              # Certificate Signing Request
│   └── ph2ai.cnf              # OpenSSL SAN config
└── HOSTINGER_DEPLOYMENT_GUIDE.md
```

We have also created **`website_ph2ai_deploy.zip`** in the project root so you can upload the entire bundle in a single click.

---

## Step 1: Create the Subdomain in Hostinger hPanel

1. Log in to [Hostinger hPanel](https://hpanel.hostinger.com).
2. Go to **Websites** and click **Dashboard** (or **Manage**) next to `shreejientserv.in`.
3. In the left navigation menu, search for **Subdomains** (under the **Domains** section).
4. In the **Create a Subdomain** form:
   - **Subdomain Name**: Enter `ph2ai`
   - **Custom folder for subdomain**: Keep the default: `public_html/ph2ai.shreejientserv.in` (or check "Custom folder" and set it).
5. Click **Create**.
   *Hostinger will create the DNS record and document root directory instantly.*

---

## Step 2: Upload Files via Hostinger File Manager

### Option A: 1-Click ZIP Upload (Fastest & Recommended)
1. In hPanel, go to **Files** $\to$ **File Manager** (access files of `shreejientserv.in`).
2. Navigate into `public_html/ph2ai.shreejientserv.in/` (if it was created) or the designated subdomain folder.
3. If there is a default `default.php` file from Hostinger, delete it.
4. Click the **Upload** button (top right arrow icon) $\to$ select **File**.
5. Select **`website_ph2ai_deploy.zip`** from your computer (`D:\Dev\Ph2AI\website_ph2ai_deploy.zip`).
6. Once uploaded, right-click `website_ph2ai_deploy.zip` and select **Extract**.
7. Choose the current folder as the destination.
8. Verify that `index.html`, `pitch-deck.pdf`, `.htaccess`, and the `ssl/` folder are directly in the subdomain root folder.
9. Delete `website_ph2ai_deploy.zip` to keep the directory clean.

### Option B: Direct File Upload
1. Open the subdomain folder in Hostinger File Manager.
2. Drag and drop all files from your local `D:\Dev\Ph2AI\website\` directory directly into the File Manager.

---

## Step 3: Activate SSL (HTTPS)

### Recommended: Hostinger 1-Click Free Let's Encrypt SSL
Hostinger provides automatic, free, lifetime Let's Encrypt SSL for all subdomains:
1. In hPanel, go to **Security** $\to$ **SSL**.
2. Locate `ph2ai.shreejientserv.in` in the domains list.
3. Click **Install SSL** (or **Reinstall** if pending).
4. Once active (green checkmark), toggle **Force HTTPS** to **ON**.

### Alternative: Custom Self-Signed Certificate
If you prefer to install the custom SSL certificates generated in `website/ssl/`:
1. In hPanel $\to$ **Security** $\to$ **SSL** $\to$ click the **Custom SSL** tab.
2. Select domain: `ph2ai.shreejientserv.in`.
3. Open `website/ssl/ph2ai.crt` in a text editor, copy all text, and paste into **Certificate (CRT)**.
4. Open `website/ssl/ph2ai.key` in a text editor, copy all text, and paste into **Private Key (KEY)**.
5. Click **Install SSL**.

---

## Step 4: Verification Checklist

Once deployed, verify:
- [ ] Visit `https://ph2ai.shreejientserv.in` in your browser.
- [ ] Verify the green SSL padlock appears in the address bar.
- [ ] Verify that the Cloud Run service status indicator shows **Online (200 OK)**.
- [ ] Click the **Pitch Deck (PDF)** button and confirm `pitch-deck.pdf` opens/downloads cleanly.
- [ ] Test the **Call Simulator** tabs (Steps 1 through 4) to verify interactivity.
- [ ] Click the **Dial Inbound Line: +91 7948504917** link to confirm click-to-call triggers.

---

## Step 5: Submission Platform Entry

When the submission portal opens at 6:00 PM today (20 Nov):
1. **Prototype Link**: `https://ph2ai.shreejientserv.in`
2. **Pitch Deck**: Upload `D:\Dev\Ph2AI\website\pitch-deck.pdf` (or `docs/Motabhai_Pitch_Deck.pdf`).
3. **Demo Video** (Optional): Add public Google Drive link or YouTube link.
