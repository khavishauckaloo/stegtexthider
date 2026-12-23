# Security

## What it protects

- The **content** of a message: without the password it cannot be read.
- **Integrity**: a changed or damaged message is rejected.

## What it does not protect

- **The fact that something is hidden.** Invisible characters are easy to find.
- **Weak passwords.** Someone with the text can keep guessing. Use a long one.
- **The message length**, which can be estimated from the hidden characters.
- **A compromised computer**, for example one with a keylogger.
- **Command history.** `-p` may be saved by your terminal; prefer
  `STEGTEXTHIDER_PASSWORD`.
- **Exposure with `--host`.** The web page has no login and no HTTPS.

Apps may remove the hidden characters. Attach files, and test the app first.

This project has not had an independent security audit.

## Reporting a problem

Please do not open a public issue for a security problem. Email
a.khavish.personal@gmail.com with the steps to reproduce it.
