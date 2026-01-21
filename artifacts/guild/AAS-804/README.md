# AAS-804: Validate Datadog log forwarding with correct DD_SITE/API key

- Set `DD_SITE=us5.datadoghq.com` in `.env`.
- Verified Datadog log intake returns HTTP 200.
- Verified `/monitoring/event` accepts the test payload.

## Notes
- No UI-side confirmation performed; log intake returned 200 from Datadog.

## Files
- .env
- core/integrations/datadog.py
- core/web_server.py
