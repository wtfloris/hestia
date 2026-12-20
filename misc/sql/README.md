# SQL migrations for targets

New files in this directory run automatically on production when they are merged to `master`: the deploy runs `build.sh`, which calls `misc/migrate.sh` before it starts the new containers. Merging is the approval, there is no further confirmation.

Migrations can only change data in `hestia.targets`. They run as the database user `hestia_migrations`, which has no rights on other tables, so the database refuses anything else and the deploy stops. This also covers encrypted files, which CI can't check. Other changes, such as new tables or columns, are done by hand on production before the code that needs them is merged.

## Adding a migration

- Name: `YYYYMMDD_HHMM_description.sql`, lowercase. Files run in order of name.
- No `BEGIN`, `COMMIT` or `ROLLBACK`: each file runs in its own transaction.
- The SQL runs just before the new code starts, so for a moment the old code uses the changed target.
- Never edit or rename a file after it was merged. It would not run again, or run twice. Add a new file instead.
- This repository is public. Anything that should not be, such as most target rows, must be encrypted:

```sh
# *.secret.sql is gitignored
sops --encrypt --age <public key> --input-type binary --output-type json \
    misc/sql/20260101_1200_example.secret.sql > misc/sql/20260101_1200_example.sql.enc
```

Encrypted files can't be reviewed on GitHub, and anyone can create one with the public key. Never merge one from someone else without decrypting it first.

`build.sh dev` does not run migrations. To test one, commit it and run it on the dev database:

```sh
bash misc/migrate.sh
```

## What happens on production

- The database is backed up to `~/.hestia-migrate` once per deploy, before the first new migration. The contents of `hestia.preview_cache` are left out. The last 5 backups are kept.
- The admin gets a Telegram message for each migration that was applied or failed.
- A failed migration is rolled back completely and stops the deploy, so the old containers keep running. Fix the file on `master` to try again.
- Applied files are recorded in `hestia.migrations`.

Encrypted files need `sops` and the age key in `~/.config/sops/age/keys.txt` on the production host.
