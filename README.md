# BloodBridge

A working single-centre red cell coordination pilot for administrators, donors and recipients. All dates and times use Indian Standard Time. Start with synthetic data. The application has no bundled accounts or stock.

## Start on Windows

Install Python 3.12 with the Python launcher. Extract the entire ZIP into a writable folder. Double-click **Start-Windows.bat**, choose Y the first time and enter an administrator email and a unique password of 12–128 characters twice. Password typing is hidden. Open http://127.0.0.1:5000 and sign in. Keep the terminal open. Choose N on later starts. If the launcher is unavailable, run the commands below in the extracted BloodBridge folder.

## Manual setup

Use Python 3.11 or 3.12. On Windows replace python3 with py -3 in the first command and use .venv\Scripts\activate.bat in Command Prompt for activation.

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt
    python -m flask --app app create-admin
    python app.py

Use http://127.0.0.1:5000 locally. Stop with Ctrl+C. SQLite persists records in bloodbridge.db in the current folder. The local session secret lives under instance/. Keep these private. Run from the same folder each time. Do not expose the local server to the internet.

## Walk through the workflow

1. Sign in as admin. Publish a future time under Visits. Use a separate browser profile or sign out between roles.
2. Register a donor, select O+, enable in-app alerts and book the visit. One slot accepts one donor. Cancel to reopen it. Staff can record a completed donation after the scheduled time. This creates a history entry only.
3. Register a recipient with another email. Submit an urgent request for two O+ red cell units with a fictional hospital and city. Avoid patient details. Requests are visible to their creator and staff.
4. Admin sees urgent requests immediately on refresh. Independently verify the request with the hospital before clicking Verify. Opted-in donors with the same self-reported group see an appeal on their open dashboard within a normal 30-second polling cycle. Only group labels are shared. There is no SMS, email, background push or guaranteed delivery. Contact the hospital directly in emergencies.
5. In the unit register, add two fictional cleared O+ units TEST-001 and TEST-002 with future expiry times. In Record issue, try TEST-001 twice. The system must reject this and preserve stock. Then enter TEST-001 TEST-002 and confirm to record a simulated issue. Check remaining stock, activity and recipient status. Verified requests never reserve units. Expired units are excluded at read and issue time. Refresh the page to see current counts.
6. Review visits, discard an unused unit with a reason, or suspend a donor after resolving bookings. Refresh after concurrent edits. If a connection drops, check status before resubmitting.

Only record decisions already made by qualified centre staff. Group equality is an inventory filter. The application does not determine donor eligibility, clinical compatibility, testing, crossmatching, transfusion suitability or treatment. It handles complete requests for 1–20 red cell units only.

## Implementation and tests

Browser → HTTPS Nginx → loopback Gunicorn → Flask on EC2 → DynamoDB using the EC2 role. Local mode substitutes SQLite. The single table uses string pk (user, slot, request, unit, audit) and sk (email, IST start, request ID, unit code or event ID). JSON body holds fields and v guards writes. Version checks protect multi-record changes. Issuing updates the request, each selected unit and the activity record in one transaction. The activity view shows the most recent 50 workflow events. It is not an immutable compliance log.

    python -m pip install -r requirements-test.txt
    python -m pytest -q

The suite uses temporary SQLite and Moto-emulated DynamoDB. It checks access controls, CSRF, duplicate submissions and appointments, alert privacy, stock validation, stale transactions and visit history. No AWS account is required for these tests.

## AWS deployment

See [AWS.md](AWS.md) for the CloudFormation stack, HTTPS installation, monitoring and acceptance checks. Cloud and local data are separate. Set BB_CENTRE to a public centre name, location and contact number before a supervised trial.

## Readiness limits

Use synthetic records until a centre has reviewed privacy, security, clinical workflow and operating procedures. Email addresses and reported groups are unverified. Before real use add identity verification, staff MFA, recovery and session revocation, consent and retention controls, audited access, independent release checks, traceability and recall integration. Validate data protection, backup restoration, downtime procedures and alert escalation with the operator. Limit access to approved participants. Dashboard queries read full record categories and filter on the server. Add owner and status indexes, pagination, load tests and redundancy before scaling. A single EC2 instance is a point of failure.
