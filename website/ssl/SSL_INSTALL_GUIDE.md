# SSL Installation Guide for ph2ai.shreejientserv.in on Hostinger

This folder contains pre-generated SSL certificates for `ph2ai.shreejientserv.in`:
- `ph2ai.crt`: X.509 SSL Certificate (valid for 2 years)
- `ph2ai.key`: RSA 2048-bit Private Key (unencrypted)
- `ph2ai.csr`: Certificate Signing Request
- `ph2ai.cnf`: OpenSSL SAN configuration file

---

## Method 1: Hostinger 1-Click Free Let's Encrypt SSL (Recommended)

Hostinger provides automated, globally trusted, lifetime Let's Encrypt SSL certificates for all subdomains at no cost. This ensures green padlocks across Chrome, Safari, Firefox, and Edge with zero browser security warnings for judges.

1. Log in to **Hostinger hPanel** (`hpanel.hostinger.com`).
2. Navigate to **Websites** $\to$ click **Dashboard** next to your domain (`shreejientserv.in`).
3. In the left sidebar, search for or click **Security** $\to$ **SSL**.
4. In the list of domains/subdomains, locate `ph2ai.shreejientserv.in`.
5. Click **Install SSL**.
6. Toggle **Force HTTPS** to **ON** (Hostinger will automatically redirect all HTTP traffic to HTTPS).

---

## Method 2: Installing Custom / Self-Signed Certificate via hPanel

If you want to use the provided self-signed certificates directly:

1. In Hostinger hPanel, go to **Security** $\to$ **SSL**.
2. Click the **Custom SSL** tab or **Install Custom SSL**.
3. Select domain/subdomain: `ph2ai.shreejientserv.in`.
4. Copy and paste the contents of:
   - **Certificate (CRT)**: Open `website/ssl/ph2ai.crt` and paste all lines (including `-----BEGIN CERTIFICATE-----` and `-----END CERTIFICATE-----`).
   - **Private Key (KEY)**: Open `website/ssl/ph2ai.key` and paste all lines (including `-----BEGIN RSA PRIVATE KEY-----` and `-----END RSA PRIVATE KEY-----`).
   - **Certificate Authority Bundle (CABUNDLE)**: (Leave blank for self-signed).
5. Click **Install SSL**.
