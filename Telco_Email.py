import re

def detect_timezone(log_text: str) -> str:
    """
    Priority:
    1) Extract timezone from 'Current time:' output (even if it wraps to next line)
    2) Fallback: month-based detection (Mar–Oct -> EDT, Nov–Feb -> EST)
    """

    # 1) Try extracting timezone from "Current time" (allow newline between parts)
    tz_match = re.search(
        r'Current time:.*?\b(EST|EDT|UTC)\b',
        log_text,
        flags=re.IGNORECASE | re.DOTALL
    )
    if tz_match:
        return tz_match.group(1).upper()

    # 2) Fallback: Month-based detection from syslog-style timestamps
    month_match = re.search(
        r'^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)',
        log_text,
        flags=re.MULTILINE
    )
    if not month_match:
        return "EST"  # safe default

    month = month_match.group(1)
    return "EDT" if month in {"Mar","Apr","May","Jun","Jul","Aug","Sep","Oct"} else "EST"


def anonymize_logs(raw: str) -> str:
    text = raw
    timezone = detect_timezone(text)

    # ---- Interface replacements (covers both "interface:" and "Interface:") ----
    text = re.sub(r'(\binterface:\s*)(\S+)', r'\1<Interface>', text, flags=re.IGNORECASE)
    text = re.sub(r'(\bInterface:\s*)(\S+)', r'\1<Interface>', text)

    # ---- IP replacements (covers both "peer addr:" and "MA:") ----
    text = re.sub(r'(\bpeer addr:\s*)(\d{1,3}(?:\.\d{1,3}){3})', r'\1<IP_ADDR>', text, flags=re.IGNORECASE)
    text = re.sub(r'(\bMA:\s*)(\d{1,3}(?:\.\d{1,3}){3})', r'\1<IP_ADDR>', text)

    # ---- Router token replacement after timestamp (handles extra spaces + u123/U123) ----
    # Example:
    # Dec 18 06:32:06.561 2025  U123  cfmd[2383]:
    text = re.sub(
        r'(^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\.\d+\s+\d{4}\s+)(\S+)(\s+\S+\[\d+\]:)',
        rf'\1{timezone} <RTR>\3',
        text,
        flags=re.MULTILINE
    )

    # ---- CLI prompt replacement (handles spaces around >) ----
    # Example: "USR@U123 >" or "stalin@U123>"
    text = re.sub(
        r'(^\s*)([^@\s]+)@([^>\s]+)\s*(>)',
        r'\1<USR>@<RTR> \4',
        text,
        flags=re.MULTILINE
    )

    return text

# -------- main email generator --------
CID = input("Enter Circuit ID: ")

state_input = input("Enter State (D for Down / F for Flapping): ").strip().upper()
if state_input == "D":
    State = "Down"
elif state_input == "F":
    State = "Flapping"
else:
    State = state_input  # allow user to type full word

ticket_number = input("Enter BB Ticket Number (without prefix DRQS): ").strip()
BB_Ticket_Id = "DRQS " + ticket_number

print("\nPaste Logs Below (press Enter on an empty line to finish):")
lines = []
while True:
    line = input()
    if line == "":
        break
    lines.append(line)

raw_logs = "\n".join(lines)
clean_logs = anonymize_logs(raw_logs)

subject = f"[Telco book out] Circuit ID {CID} is {State} | {BB_Ticket_Id}"

email_body = f"""Subject: {subject}

Dear Telco,

This is regarding Circuit ID {CID} is {State}. Could you please raise a ticket for investigation?

{clean_logs}

Bloomberg Internal Ref. - {BB_Ticket_Id}

Thank you,

Regards,
Bloomberg Networks
"""

print("\n----- Generated Email -----\n")
print(email_body)