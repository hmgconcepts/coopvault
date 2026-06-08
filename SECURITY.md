# Security Policy

## Supported Versions

| Version | Supported |
|---------|-----------|
| 1.x.x   | ✅ Active support |

## Reporting a Vulnerability

**Please do NOT report security vulnerabilities through public GitHub Issues.**

If you discover a security vulnerability in CoopVault, please report it responsibly by contacting the author directly:

- **Email:** Contact via [LinkedIn](https://linkedin.com/in/adewalesamsonadeagbo)
- **GitHub:** [@cssadewale](https://github.com/cssadewale)

### What to Include

Please include as much of the following as possible:

- Type of vulnerability (e.g. SQL injection, authentication bypass, data exposure)
- Full path of the source file(s) related to the issue
- Location of the affected source code (tag/branch/commit or direct URL)
- Step-by-step instructions to reproduce the issue
- Proof-of-concept or exploit code (if possible)
- Impact assessment — what data or functionality could be affected

### What to Expect

- **Acknowledgement** within 48 hours of your report
- **Assessment** of the vulnerability within 7 days
- **Fix** deployed as soon as reasonably possible depending on severity
- **Credit** in the release notes if you wish (optional)

## Security Best Practices for Deployers

When deploying CoopVault in production, please follow these guidelines:

### Secrets Management
- Generate a strong `SECRET_KEY` (minimum 32 random characters):
  ```bash
  python -c "import secrets; print(secrets.token_hex(32))"
  ```
- Never commit `.env` files to version control
- Rotate `SECRET_KEY` if you suspect it has been compromised
- Use environment variable injection (Render, Vercel, Docker secrets) — never hardcode

### Database
- Use Supabase Row Level Security (RLS) for additional data protection
- Enable Supabase's built-in Point-in-Time Recovery (PITR)
- Regularly review Supabase access logs

### Authentication
- Enable Two-Factor Authentication (2FA) for all admin accounts immediately after deployment
- Change all default credentials from `seed.py` before going live
- The login rate limiter blocks IPs after 5 failed attempts for 15 minutes — do not disable this

### Network
- Always deploy behind HTTPS (Render and Vercel enforce this automatically)
- Set `FRONTEND_URL` precisely to avoid overly permissive CORS
- Do not expose the Celery Flower monitor (`localhost:5555`) publicly in production

### Webhooks
- Verify Paystack/Flutterwave webhook signatures — CoopVault does this automatically
- Keep webhook secrets (`webhook_secret`) in the database encrypted
- Rotate webhook secrets if you suspect compromise

### Audit Trail
- Review the audit log (`/api/v1/audit-logs`) regularly for suspicious activity
- The audit log is immutable — actions are never deleted
- Export audit logs periodically for external archival
