# Examples

These files are safe placeholders for local labs and documentation. Keep generated output and real data out of this directory.

- `targets.lab.txt` - example target list for an isolated lab.
- `stealth_post.conf.example` - example local-only FTPS configuration.
- `users.import.csv` - sample CSV shape for `UserManagement.ps1` lab imports using encrypted password strings.
- [`sample_logs.json`](sample_logs.json) - synthetic service logs for documentation and local demos.

Generate an `EncryptedPassword` value on the target machine:

```powershell
Read-Host -AsSecureString | ConvertFrom-SecureString
```

Do not commit real targets, credentials, tenant names, scan output, packet captures, or customer data.
