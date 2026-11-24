# PostgreSQL driver setup

## Dependency contract

The backend pins the PostgreSQL driver in `backend/requirements.txt`:

```text
psycopg[binary]==3.3.9
```

The SQLAlchemy URL must use the psycopg 3 dialect:

```text
postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE
```

Plain `postgresql://...` URLs are accepted by `scripts/check_pg_driver.py`,
which normalises them to `postgresql+psycopg://...`. In `backend/.env`, use the
SQLAlchemy form explicitly.

Use `python -m pip` rather than `pip.exe`; this works even where a host policy
blocks the standalone pip executable.

## Reproducible installation

Use the same Python minor version in development, staging, and production. The
project supports Python 3.11+ and was developed with Python 3.14. For AWS,
Python 3.12 is the recommended pinned runtime unless your platform standard
requires another supported version.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Linux:

```bash
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

The exact version pins in `requirements.txt` are the reproducibility contract.
Do not replace `psycopg[binary]` with another PostgreSQL driver unless the
connection URL and test suite are updated and revalidated.

## Windows development

### Recommended: WSL2 Linux environment

Use WSL2 with Ubuntu and follow the Linux installation commands above. A Linux
environment uses the same manylinux wheels expected in AWS and avoids Windows
native library policy differences.

### Native Windows with host Application Control

Do **not** disable Windows Application Control or other endpoint protections.

On the rehearsal host, the pip-provided `psycopg` binary DLL was blocked:

```text
ImportError: no pq wrapper available
DLL load failed while importing pq: An Application Control policy has blocked this file.
```

The supported native-Windows rehearsal configuration is:

1. Install the official signed PostgreSQL Windows binaries from EDB:
   `https://sbp.enterprisedb.com/getfile.jsp?fileid=1260728`
2. Record the archive hash. The rehearsal archive SHA-256 was:
   `520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91`
3. Verify the executable signature. `initdb.exe` was valid and signed by
   EnterpriseDB Corporation.
4. For each PowerShell session that runs PostgreSQL tooling:

   ```powershell
   $env:PATH = 'C:\Users\gajul\AppData\Local\Temp\opencode\phase2_postgres\pgsql\bin;' + $env:PATH
   $env:PSYCOPG_IMPL = 'python'
   ```

5. Verify connectivity:

   ```powershell
   python -m scripts.check_pg_driver `
     --url 'postgresql+psycopg://postgres@127.0.0.1:5432/pathfinder_phase2'
   ```

`PSYCOPG_IMPL=python` selects psycopg's pure-Python implementation and uses the
signed EDB `libpq.dll`. It is a Windows development/rehearsal fallback, not a
production deployment requirement.

Where Application Control permits the binary wheel, `psycopg_impl` will report
`binary` and no override is needed.

## Linux production on AWS

For Amazon EC2, ECS, EKS, or AWS Elastic Beanstalk with Amazon Linux 2023 or
Ubuntu:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

`psycopg[binary]==3.3.9` provides manylinux wheels with a bundled `libpq`, so no
system PostgreSQL client package is required for the pinned setup. If your
security standard forbids bundled libraries, use a reviewed alternative based
on `psycopg==3.3.9` plus the OS `libpq` package, then revalidate the full test
suite.

For RDS or Aurora, require TLS and URL-encode any special characters in the
password:

```text
DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE?sslmode=require
```

Store `DATABASE_URL` in AWS Systems Manager Parameter Store, Secrets Manager,
or the platform's secret mechanism. Never commit it.

Verify runtime connectivity after deployment:

```bash
python -m scripts.check_pg_driver --url "$DATABASE_URL"
```

A successful result contains `"select_1": 1` and `"passed": true`.

## Linux wheel preflight

The Linux manylinux wheel for the pinned driver can be checked from a Windows
host without installing a Linux runtime:

```powershell
python -m pip download --only-binary=:all: `
  --platform manylinux2014_x86_64 `
  --python-version 3.12 `
  --implementation cp --abi cp312 `
  -d 'C:\Users\gajul\AppData\Local\Temp\opencode\pg_driver_wheelcheck' `
  'psycopg[binary]==3.3.9'
```

This verifies dependency resolvability and wheel availability. It does not
replace a runtime connectivity check in the actual AWS environment.

## Linux CI runtime check

A ready-to-run GitHub Actions workflow is provided at
`.github/workflows/linux-driver-check.yml`. On a repository with Actions
enabled, it:

- runs on `ubuntu-latest`;
- installs the pinned `requirements.txt`, including `psycopg[binary]==3.3.9`;
- starts a PostgreSQL 17 service with a throwaway CI-only password;
- runs `scripts/check_pg_driver.py`;
- asserts `SELECT 1` succeeds and reports `passed: true`.

The workflow has **not** been executed in this environment because the
repository has no configured remote and no authenticated CI/AWS runner was
available. Linux runtime verification is therefore recorded as pending in
`docs/PHASE_2_MIGRATION_REPORT.md` and
`docs/STAGING_VERIFICATION_REPORT.md`. No runtime pass is claimed until the
workflow or an equivalent AWS Linux host produces evidence.
