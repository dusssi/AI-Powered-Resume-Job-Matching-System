# Brevo SMTP configuration

CareerMatch AI uses Python's standard SMTP library, so no Brevo SDK or additional package is required. Brevo is the selected free-tier transactional email provider for password-reset delivery.

## Configure

1. Create a Brevo account and verify the sender address/domain.
2. Generate an SMTP key in Brevo. This is different from a Brevo API key.
3. Copy `docker-compose.app.env.example` to a private `.env.app`.
4. Set:

```env
EMAIL_SMTP_HOST=smtp-relay.brevo.com
EMAIL_SMTP_PORT=587
EMAIL_SMTP_USERNAME=YOUR_BREVO_SMTP_LOGIN
EMAIL_SMTP_PASSWORD=YOUR_BREVO_SMTP_KEY
EMAIL_SMTP_STARTTLS=true
EMAIL_SMTP_SSL=false
EMAIL_FROM_ADDRESS=your-verified-sender@example.com
FRONTEND_BASE_URL=http://localhost:8080
```

For local Vite development, use `FRONTEND_BASE_URL=http://localhost:5173`. For deployed environments, use the public HTTPS frontend origin.

The free plan has provider-defined sending limits and eligibility conditions. Confirm the current quota in your Brevo account before relying on it.

## Security and validation

- SMTP credentials are backend-only and must never use a `VITE_*` prefix.
- Use STARTTLS on port 587 or implicit SSL, never both simultaneously.
- The sender address must be verified in Brevo.
- Reset tokens are single-use, stored as hashes, and expire after 30 minutes.
- Unit tests mock SMTP and verify configuration, TLS mode, message contents and sanitized failures.
- Real inbox delivery is an operator acceptance test after credentials are configured.
