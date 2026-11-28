# Wispr Bharat / Scaler Voice AI hackathon image.
#
# Telephony-first: there is NO product click-UI. The phone call is the product.
# Docker provides /health for auto-check and / for judge instructions.
# Real voice demo needs a live provider number (Exotel / Twilio / similar)
# streaming into /voice/inbound/<token> — judges should dial +91 79485 04917.
# Informational website only: https://ph2ai.shreejientserv.in
#
FROM python:3.12-slim

WORKDIR /workspace

COPY pyproject.toml requirements.txt ./
COPY src ./src

RUN pip install --no-cache-dir .[voice]

# Public landing + health work without real cloud secrets.
# Replace these tokens in real deployments; they only satisfy startup validation.
ENV PORT=8080 \
    PYTHONUNBUFFERED=1 \
    PH2AI_PUBLIC_LANDING=1 \
    MOTABHAI_VOICE_TOKEN=ph2ai_wispr_judge_public_demo_token_xx \
    MOTABHAI_BRIDGE_ID=ph2ai_wispr_bridge1 \
    MOTABHAI_MAX_SECONDS=570 \
    MOTABHAI_PAIR_TIMEOUT_SECONDS=45

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)"]

CMD ["sh", "-c", "exec uvicorn motabhai.server:app --host 0.0.0.0 --port ${PORT:-8080} --workers 1 --no-access-log --log-level warning --ws-max-size 150000"]
