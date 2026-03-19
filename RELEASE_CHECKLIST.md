# Release Checklist

## Security
- [ ] Old Gmail app password revoked
- [ ] `.env` is not committed
- [ ] `.gitignore` is active
- [ ] No secrets remain in git history

## Functionality
- [ ] App starts successfully
- [ ] Dashboard loads
- [ ] Can create apartment
- [ ] Can create cleaner
- [ ] Can add cleaning
- [ ] Can generate invoice PDF
- [ ] Can send invoice email
- [ ] Can mark invoice paid
- [ ] Can add/edit/delete expense
- [ ] Accounting totals load
- [ ] SAF-T export works
- [ ] Payment reminders work
- [ ] Backup and restore work

## Data safety
- [ ] Automatic startup backup created
- [ ] Manual backup works
- [ ] Restore works and app reopens cleanly

## GitHub
- [ ] README added
- [ ] `.env.example` added
- [ ] `data/cleaning.db` not tracked
- [ ] `backups/`, `reports/`, `logs/` not tracked