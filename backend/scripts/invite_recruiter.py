"""Administrator-only local utility; writes an invitation without printing it.

Run: python -m backend.scripts.invite_recruiter --email recruiter@example.com --output invitation.txt
Transfer the generated file privately, then remove it. Never commit invitation files.
"""
import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jwt
from pydantic import TypeAdapter, EmailStr

from backend.app.services.security import SECRET_KEY, ALGORITHM


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--email", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    email = str(TypeAdapter(EmailStr).validate_python(args.email)).strip().lower()
    token = jwt.encode({"sub": email, "aud": "recruiter-registration",
        "exp": datetime.now(timezone.utc) + timedelta(hours=24)}, SECRET_KEY, algorithm=ALGORITHM)
    # Exclusive creation prevents accidental overwriting of an existing file.
    with args.output.open("x", encoding="utf-8") as output:
        output.write(token)


if __name__ == "__main__":
    main()
