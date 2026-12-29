# Security Policy

All rights reserved, Western Region Robotics Forum.

The Western Region Robotics Forum (WRRF) is an all-volunteer nonprofit. This website holds staff accounts, contact
and volunteer messages, and documents, some of them about students. If you find a way to see or change something
you should not, please tell us.

## How to Report

- **Security contact.** When WRRF has a security group address, it is published at
  `https://wrrf.org/.well-known/security.txt` (the Security contact email block in Staff > Website Content; the
  proposal is security@wrrf.org, a group that reaches at least two people). Use that address.
- **Until then**, use the primary contact email shown on the Contact page (the proposal is info@wrrf.org; it is
  not live yet while WRRF moves to Google Workspace) or, more dependably, the contact form at
  `https://wrrf.org/contact` with the topic that fits best. Say it is a security report, give the page address, and
  describe what you saw. Do not include anyone's personal information in the message.
- A concern about the safety of a young person is not a website security report: use the Safety and Reporting
  page (`https://wrrf.org/safety`), or tell the event's lead in person. A dedicated safety address is being set up;
  until it is live, that page points to a channel that works today, not to the new address.

## What to Expect

The people who read reports are volunteers. We aim to acknowledge a report within a week and to fix serious
problems as soon as a maintainer can. We cannot promise a response time, and there is no bug bounty. We will tell
you when the problem is fixed and, if you wish, thank you by name.

## In Scope

- The website at wrrf.org (including its CalGames and Conference sections and the staff area at `/staff`).
- Especially: staff-only documents or pages reachable without signing in; anything that exposes students'
  personal information or images; sign-in, session, or form protections that can be bypassed.

Not in scope: Google Workspace, Google Forms, YouTube, social media accounts, The Blue Alliance, or any other
service WRRF links to (report to that service), and reports from automated scanners without a demonstrated
problem.

## Testing Rules

- Use your own test data. Do not sign in with an account that is not yours, do not guess passwords, and do not
  run automated attacks or load tests.
- Never download, keep, or share personal information or images of students or volunteers. If you reach any, stop
  and report what you found without copying it.
- Do not submit large numbers of messages through the contact or volunteer forms.

## For Maintainers

- Keep the posture described in the README (Privacy and Security Posture) and DEPLOYMENT.md (Security).
- Never commit a secret, a database, a backup, or an export; keep the pre-commit hook on
  (`git config core.hooksPath .githooks`).
- When a report arrives: confirm it on a private copy (never on the live data), fix it, run the full test suite and
  `python -m app smoke`, and record what happened. If personal information was exposed, tell the President and
  follow WRRF's incident steps; California law may require notifying the people affected.
- Fill in the Security contact email block only once the group address exists and reaches at least two people.
