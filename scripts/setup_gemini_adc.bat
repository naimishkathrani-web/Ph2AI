@echo off
echo ============================================================
echo  Gemini ADC setup for Ph2AI Siebel Bridge
echo  Sign in with the Google account that owns project motabhai-514305
echo  (motabhaicalling@gmail.com is already the gcloud user account)
echo ============================================================
echo.
"C:\Program Files (x86)\Google\Cloud SDK\google-cloud-sdk\bin\gcloud.cmd" auth application-default login --scopes=https://www.googleapis.com/auth/cloud-platform
echo.
echo Exit code: %ERRORLEVEL%
if exist "%APPDATA%\gcloud\application_default_credentials.json" (
  echo SUCCESS: ADC file created at
  echo %APPDATA%\gcloud\application_default_credentials.json
) else (
  echo ADC file not found yet. If browser finished, re-check path.
)
echo.
pause
