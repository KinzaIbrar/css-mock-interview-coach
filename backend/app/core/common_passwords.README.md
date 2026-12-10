# common_passwords.txt — source and licence

Downloaded verbatim (no edits) from:

    https://raw.githubusercontent.com/danielmiessler/SecLists/master/Passwords/Common-Credentials/10k-most-common.txt

Repository: https://github.com/danielmiessler/SecLists
Licence: MIT (Copyright (c) 2018 Daniel Miessler) — full text at
https://github.com/danielmiessler/SecLists/blob/master/LICENSE

Fetched: 2026-12-10. One password per line, no header. Used by `app/core/passwords.py` to reject the
most common passwords at registration, password change and password reset (never at login — see
backend.md §2 / specs/safety.md; existing accounts created before this policy keep working).
