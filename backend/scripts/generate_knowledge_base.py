"""Generate ResolveAI's Phase 3 demonstration knowledge base.

The documents are intentionally authored summaries rather than copied vendor
content. Source links are recorded in source_manifest.json so future RAG work
can expose provenance with retrieved chunks.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    ListFlowable,
    ListItem,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
TECHNICAL_DIR = ROOT / "knowledge_base" / "technical"
POLICIES_DIR = ROOT / "knowledge_base" / "policies"
MANIFEST_PATH = ROOT / "knowledge_base" / "source_manifest.json"


@dataclass(frozen=True)
class TechnicalDocument:
    document_id: str
    filename: str
    title: str
    problem: str
    symptoms: tuple[str, ...]
    causes: tuple[str, ...]
    steps: tuple[str, ...]
    safety: tuple[str, ...]
    escalation: tuple[str, ...]
    references: tuple[str, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class PolicyDocument:
    document_id: str
    filename: str
    title: str
    purpose: str
    rules: tuple[str, ...]
    workflow: tuple[str, ...]
    escalation: tuple[str, ...]
    references: tuple[str, ...] = ()


SOURCES = {
    "windows": "https://support.microsoft.com/en-us/support/get-help/windows-troubleshooters",
    "wifi": "https://support.microsoft.com/en-gb/windows/experience/connectivity-networking/fix-wi-fi-connection-issues-in-windows",
    "vpn": "https://learn.microsoft.com/en-us/troubleshoot/windows-server/networking/troubleshoot-remote-access-vpn-and-aovpn-guidance",
    "performance": "https://support.microsoft.com/en-us/windows/experience/performance-optimization/tips-to-improve-pc-performance-in-windows?linkId=180300671",
    "printer": "https://support.microsoft.com/en-us/windows/hardware/printer/fix-printer-connection-and-printing-problems-in-windows",
    "outlook": "https://support.microsoft.com/en-us/outlook/issues-sending-and-receiving-email",
    "teams": "https://support.microsoft.com/en-us/teams/troubleshooting/i-can-t-reconnect-to-microsoft-teams",
    "linux": "https://ubuntu.com/tutorials/command-line-for-beginners",
    "browser": "https://support.mozilla.org/en-US/kb/troubleshoot-and-diagnose-firefox-problems",
}


TECHNICAL_DOCUMENTS = (
    TechnicalDocument(
        "TECH-WIN-001", "Windows_Troubleshooting.pdf", "Windows Troubleshooting", "A practical first-response guide for common Windows workstation failures, including update, startup, settings, and application issues.",
        ("Windows starts slowly or fails to reach the desktop.", "Updates repeatedly fail or request a restart.", "Settings, search, or a built-in troubleshooter does not open.", "A recently installed driver or application caused a new fault."),
        ("Pending updates or a damaged update cache.", "Low disk space, high startup load, or a runaway process.", "Driver, service, permissions, or profile corruption.", "A hardware fault or an incompatible third-party application."),
        ("Record the exact symptom, time, recent changes, device name, and any visible error code.", "Restart once after saving work; a restart completes many pending updates and clears transient service state.", "Check Windows Update and install available updates from Settings. Restart when prompted.", "Open Task Manager to note CPU, memory, disk, and startup-app usage. Do not end an unknown process just because it is busy.", "Use the Get Help app's relevant Windows troubleshooter. Capture its result before changing multiple settings.", "If the issue persists, test with a standard user profile or safe diagnostic mode only when directed by IT."),
        ("Back up important work before resets, driver changes, or profile repairs.", "Do not download drivers or repair tools from unofficial websites.", "Do not disable antivirus, firewall, or update controls as a first step.", "Administrator actions should be performed only with approved support instructions."),
        ("Escalate after the documented steps fail, if the device cannot boot, or if storage, disk, or memory errors are suspected.", "Escalate immediately for suspected malware, repeated blue screens, lost data, or a device used for a business-critical deadline.", "Include screenshots, error codes, update history, recent changes, and the steps already attempted."),
        (SOURCES["windows"], SOURCES["performance"]),
        ("This is a platform-neutral triage guide. Windows menus vary slightly by Windows 10/11 build and organizational policy.", "A support technician may request diagnostic logs; do not attach files containing credentials or personal data."),
    ),
    TechnicalDocument(
        "TECH-NET-002", "WiFi_Connectivity.pdf", "Wi-Fi Connectivity", "A structured way to diagnose a device that cannot join Wi-Fi, has limited Internet access, or drops the connection during work.",
        ("The Wi-Fi network is missing or the adapter appears disabled.", "The device connects but shows No Internet.", "The connection is slow or drops repeatedly.", "Other devices work, but one workstation cannot connect."),
        ("Weak signal, interference, or the device being on the wrong SSID.", "Incorrect credentials, DHCP/DNS failure, proxy configuration, or an access-point outage.", "Power-saving settings, driver problems, congestion, or a failing adapter.", "A network access policy, captive portal, or VPN/proxy interaction."),
        ("Check whether the issue affects one device, one location, one SSID, or every user. Test a known-good website.", "Move closer to the access point and confirm Wi-Fi is enabled. Reconnect to the approved SSID instead of an open lookalike network.", "Restart Wi-Fi from Settings, then restart the device and, only when authorized, the local access point.", "Run the Windows network troubleshooter. Record the displayed icon and whether an IP address is present.", "If instructed by IT, use ipconfig /all to inspect address and DNS values, then use ipconfig /renew or ipconfig /flushdns. Do not change corporate DNS without approval.", "Compare with a second device or wired connection. Stop testing if the pattern indicates a site-wide outage."),
        ("Never share a Wi-Fi password in a ticket or chat transcript.", "Do not factory-reset a router or alter enterprise access-point settings.", "Network reset removes saved adapters and can require VPN or virtual-switch reconfiguration; use it only as a last local step with approval.", "Avoid repeatedly reconnecting to unknown public networks while handling company data."),
        ("Escalate when multiple employees or locations are affected, the approved SSID is unavailable, or authentication fails for known-good credentials.", "Escalate if the device reports a hardware/driver error, receives a 169.254.x.x address repeatedly, or loses connectivity during a critical business activity.", "Attach location, SSID name without its password, time range, affected devices, and test results."),
        (SOURCES["wifi"], SOURCES["windows"]),
        ("A Wi-Fi connection can be healthy while a particular website or application is unavailable; test more than one destination.", "Ethernet testing is useful because it separates local Wi-Fi issues from broader Internet or service issues."),
    ),
    TechnicalDocument(
        "TECH-NET-003", "VPN_Troubleshooting.pdf", "VPN Troubleshooting", "A safe client-side workflow for VPN sign-in, tunnel establishment, and loss of internal access.",
        ("VPN authentication loops or rejects otherwise valid sign-in.", "The VPN connects but internal applications remain unreachable.", "The tunnel drops when Wi-Fi changes or a video call begins.", "Internet access stops after the VPN connects."),
        ("Unstable local Internet, expired credentials, device time drift, or an MFA problem.", "Certificate, client profile, DNS, routing, firewall, or policy mismatch.", "Blocked VPN ports, NAT behavior, overloaded concentrator, or a stale client process.", "Full-tunnel routing, split-tunnel policy, or an organization-wide service incident."),
        ("Confirm ordinary Internet access first and note the VPN client name, profile, error text, time, and network type.", "Quit and reopen the approved VPN client, then sign in again. Complete MFA only through the expected company prompt.", "Verify the system clock is automatic and correct. Do not manually install a certificate or change security settings.", "Try the approved fallback network, such as a wired connection or mobile hotspot, if policy permits.", "Check the IT status channel before repeatedly retrying. Capture the client log location if IT documentation identifies one.", "If connected but internal services fail, record the affected hostname/application and whether public websites still work."),
        ("Never send passwords, MFA codes, private keys, or certificate files to support.", "Do not disable endpoint protection or bypass certificate warnings.", "Do not change tunnel type, routes, or firewall ports without an authorized administrator.", "A VPN reconnect can interrupt calls and unsaved work; notify the user before testing it."),
        ("Escalate immediately when multiple users cannot connect, a business-critical system is unreachable, or a certificate/MFA policy error is shown.", "Escalate after one clean reconnect and one approved alternate-network test fail.", "Include client version, profile name, error code, network type, timestamps with time zone, and whether the issue affects internal or public access."),
        (SOURCES["vpn"], "https://learn.microsoft.com/en-us/troubleshoot/windows-client/networking/l2tp-ipsec-vpn-client-connection-issue"),
        ("VPN behavior is organization-specific. The internal VPN runbook and current service status always take precedence over this general guide.", "Port and certificate examples in vendor documentation are diagnostic context, not permission to alter a managed network."),
    ),
    TechnicalDocument(
        "TECH-WIN-004", "Slow_Computer_Fixes.pdf", "Slow Computer Fixes", "A measured workflow for separating startup load, storage pressure, updates, thermal limits, and failing hardware from application-specific slowness.",
        ("Boot, sign-in, or application launch is unusually slow.", "The cursor stutters or the system freezes during normal work.", "Fans run loudly, the device runs hot, or battery life drops suddenly.", "Only one application is slow while other applications are normal."),
        ("Too many startup/background processes, low free storage, pending updates, or a heavy browser session.", "High CPU, memory, or disk usage from a single process.", "Thermal throttling, power mode, malware, failing storage, or aging hardware.", "A slow network or service being mistaken for local computer slowness."),
        ("Reproduce the delay and note whether it affects the whole computer or one application.", "Open Task Manager and observe CPU, memory, disk, and network for several minutes. Record the top process names.", "Restart the device and install approved Windows and application updates.", "Free space using Storage settings or approved cleanup tools. Do not delete unknown system folders.", "Review Startup apps and disable only nonessential, recognized applications; document any change.", "Run the approved security scan and compare performance on battery versus AC power.", "If storage health, temperature, repeated crashes, or physical noise is abnormal, stop troubleshooting and escalate."),
        ("Save work before ending processes or restarting.", "Do not install third-party 'optimizer' or registry-cleaner tools.", "Do not delete business data to free space; use approved storage locations and retention rules.", "Performance mode may increase heat and battery use; change it only for a specific test."),
        ("Escalate when performance remains poor after updates, startup review, storage cleanup, and a security scan.", "Escalate immediately for suspected malware, data loss, SMART/storage alerts, smoke, liquid damage, or repeated hardware crashes.", "Include resource observations, device model, OS build, free space, recent changes, and whether the issue is user-specific."),
        (SOURCES["performance"], SOURCES["windows"]),
        ("Performance advice is diagnostic, not a guarantee of improvement. Older hardware may have a physical capacity limit.", "Use approved endpoint-management tools for fleet-wide remediation rather than ad-hoc local scripts."),
    ),
    TechnicalDocument(
        "TECH-PRN-005", "Printer_Troubleshooting.pdf", "Printer Troubleshooting", "A first-response checklist for printers that are missing, offline, stuck in queue, printing incorrectly, or failing from a specific application.",
        ("The printer is not found or appears offline.", "Jobs remain in the queue or the spooler stops.", "The test page works but an application print fails.", "Output is blank, misaligned, slow, or visibly degraded."),
        ("Power, cable, network, paper, ink/toner, or printer-side error.", "Wrong default printer, stale queue, spooler state, driver incompatibility, or permissions.", "The workstation and printer are on different networks or a shared printer is unavailable.", "Application-specific formatting, document permissions, or a failing consumable."),
        ("Check the printer display, power, paper, cover, ink/toner, and physical connections.", "Confirm the workstation is on the approved network and that the printer name matches the assigned device.", "Print a printer test page or configuration page from the printer or Windows settings.", "Pause and clear only the user's stale jobs. If the queue is shared, ask before removing other users' jobs.", "Restart the printer and, when approved, restart the Windows Print Spooler service.", "Remove and reinstall the printer using Windows Settings and an approved manufacturer driver when necessary.", "Test from a second application and record whether the failure is app-specific."),
        ("Do not open a printer containing a service warranty seal or reach into moving parts.", "Do not delete a shared queue or change server-side drivers without printer-owner approval.", "Treat printed pages as potentially confidential; collect and dispose of test pages securely.", "Do not use random driver download sites or firmware packages."),
        ("Escalate when the printer is shared and affects multiple people, when a hardware error persists, or when driver/server access is required.", "Escalate high-volume or business-critical print failures with the printer asset/location and queue name.", "Include test-page result, queue status, error message, application name, and whether other users are affected."),
        (SOURCES["printer"], "https://support.microsoft.com/en-us/windows/hardware/printer/fix-printing-problems-in-word-excel-or-other-apps"),
        ("Printer menus differ by manufacturer. Follow the device's approved service manual for hardware-specific steps.", "The Windows support article notes that printer setup and driver behavior vary across devices and Windows versions."),
    ),
    TechnicalDocument(
        "TECH-M365-006", "Outlook_Email_Issues.pdf", "Outlook Email Issues", "A diagnostic sequence for common Outlook send/receive, sync, search, profile, and attachment problems.",
        ("Messages remain in the Outbox or new mail does not arrive.", "Outlook repeatedly asks for credentials or shows Disconnected.", "Search is incomplete, slow, or missing recent messages.", "Attachments fail, calendar updates lag, or Outlook closes unexpectedly."),
        ("Network, service status, mailbox quota, licensing, authentication, or an outdated client.", "A damaged profile, local cache, add-in conflict, or synchronization backlog.", "Attachment policy, file size, permissions, or a recipient-side restriction.", "The issue may affect Outlook only while webmail works, or affect the whole organization."),
        ("Check whether webmail or another known-good mailbox view works and note the exact error.", "Confirm Outlook is online, allow a short synchronization period, and check the Outbox for a specific stuck message.", "Restart Outlook and the workstation after saving work. Test with a small message to a known internal recipient.", "Review mailbox storage, attachment size, and recipient address. Do not resend sensitive mail repeatedly.", "Temporarily disable only approved add-ins for diagnosis, or test Outlook in its supported safe/diagnostic mode.", "If webmail works but desktop Outlook fails, collect version/build and profile information for profile repair.", "Check the organization's service status before changing the profile or reinstalling Office."),
        ("Never share mailbox passwords or export a mailbox to an unapproved location.", "Do not delete a profile or cached data before confirming server-side mail is available.", "Do not open unexpected attachments merely to test delivery.", "Email may contain personal or confidential data; use redaction when attaching screenshots or logs."),
        ("Escalate when multiple users are affected, webmail is also unavailable, or mail is business-critical and delayed.", "Escalate suspected account compromise, repeated MFA prompts, data loss, or a mailbox quota/licensing issue.", "Include client type, version, error text, timestamps, test recipients, and whether webmail succeeds."),
        (SOURCES["outlook"], "https://support.microsoft.com/en-us/outlook/i-can-t-send-or-receive-messages-in-outlook"),
        ("Microsoft distinguishes classic Outlook and new Outlook experiences; use the troubleshooting path that matches the installed client.", "Do not infer a service outage from one desktop client until a second access path has been tested."),
    ),
    TechnicalDocument(
        "TECH-M365-007", "Microsoft_Teams_Issues.pdf", "Microsoft Teams Issues", "A practical sequence for Teams connectivity, sign-in, call quality, cache, and meeting problems.",
        ("Teams remains on Connecting or repeatedly reconnects.", "Calls have poor audio/video or screen sharing fails.", "Messages or presence appear stale.", "The desktop client fails while Teams on the web works, or vice versa."),
        ("Local Internet, VPN/proxy, service incident, client cache, outdated app, or permissions.", "Microphone/camera selection, device drivers, bandwidth, or another application using the device.", "Account policy, meeting role, tenant configuration, or a stale session."),
        ("Test a known-good website, then note whether the problem affects chat, meetings, calls, or all Teams features.", "Check the organization's status channel and confirm the user is signed in to the correct work account.", "Quit and reopen Teams, then sign out and back in. Test the web client to separate client from account/service problems.", "For a call issue, check the selected microphone, speaker, camera, and operating-system privacy permissions.", "Move to a stable network and pause nonessential high-bandwidth activity. Keep VPN testing within company policy.", "Clear the Teams cache only using the approved support procedure and only after Teams is fully quit.", "Record call time, participant scope, device, network type, and any meeting diagnostic data available to the user."),
        ("Do not delete organization data beyond the documented cache location.", "Do not install unofficial Teams builds or browser extensions that capture meetings.", "Treat meeting recordings, chat exports, screenshots, and logs as potentially confidential.", "Ask before restarting a live meeting device or disconnecting a user from a call."),
        ("Escalate when a service incident is suspected, multiple participants are affected, or an essential meeting cannot proceed.", "Escalate policy, licensing, tenant, or account permission errors to the appropriate administrator.", "Include client/platform, error text, meeting time, affected features, web-versus-desktop result, and network/VPN context."),
        (SOURCES["teams"], "https://support.microsoft.com/en-gb/teams/platform/troubleshoot-in-microsoft-teams"),
        ("The official Microsoft guidance recommends checking Internet access, restarting/signing in again, and testing cache or web access as appropriate.", "Teams behavior changes over time; confirm current tenant guidance before recommending client cache removal."),
    ),
    TechnicalDocument(
        "TECH-SW-008", "Software_Installation.pdf", "Software Installation", "A safe checklist for requesting, installing, updating, or repairing business software on managed devices.",
        ("An installer is blocked, fails, or requests administrator approval.", "The application installs but will not launch or activate.", "An update breaks compatibility or reports missing dependencies.", "The requested software is unavailable in the approved catalog."),
        ("Unsupported OS/version, insufficient permissions, disk space, licensing, or security policy.", "Corrupt installer, incompatible dependency, endpoint protection block, or conflicting version.", "Network/proxy, package-repository, certificate, or vendor service issue.", "The software may be prohibited, unlicensed, or not approved for company data."),
        ("Confirm the business purpose, requested version, device, operating system, license owner, and data classification.", "Search the approved company software catalog before downloading anything. Confirm publisher and package integrity where the catalog provides it.", "Close unsaved work and ensure adequate disk space. Create a restore or rollback point only through approved management tooling.", "Run the installer using normal user permissions first; provide an administrator prompt to IT rather than bypassing policy.", "Record the exact installer name/version, error code, install location, and whether the issue occurs for another approved user.", "Test launch, sign-in, licensing, update behavior, and access to required files without entering real confidential data.", "If the application is unapproved or requests risky permissions, stop and route the request for review."),
        ("Never use pirated, cracked, or unofficial installers.", "Do not disable endpoint protection, SmartScreen, application control, or certificate validation.", "Do not grant administrator access to unknown vendors or remote-control tools.", "Avoid uploading company files to an unapproved application while testing."),
        ("Escalate when administrator rights, licensing, security review, packaging, or vendor support is required.", "Escalate immediately for malware warnings, suspicious publisher identity, unexpected data access, or repeated system instability.", "Include business justification, software/version, publisher, source, device details, error text, and security classification."),
        (SOURCES["windows"],),
        ("The Windows troubleshooter reference is used for general compatibility and repair guidance. ResolveAI should later connect this topic to an organization-specific software catalog and approval workflow.",),
    ),
    TechnicalDocument(
        "TECH-LNX-009", "Linux_Troubleshooting.pdf", "Linux Troubleshooting", "A beginner-friendly triage guide for Ubuntu-like Linux workstations and development environments without assuming one distribution or desktop environment.",
        ("A command fails, a package cannot be installed, or a service does not start.", "Network, DNS, permissions, or filesystem errors appear.", "The desktop is slow, unresponsive, or cannot mount a device.", "A development tool behaves differently after an update."),
        ("Incorrect command, PATH, permissions, package metadata, or repository configuration.", "DNS/network failure, disk full, service configuration, dependency conflict, or kernel/driver issue.", "Distribution differences, shell configuration, container/virtual environment state, or user-specific files."),
        ("Record distribution and release, kernel version, shell, exact command, full error text, and what changed recently.", "Check basic state with non-destructive commands such as pwd, ls, whoami, df -h, free -h, ip addr, and systemctl status for a named service.", "Confirm the command exists with command -v and inspect PATH before reinstalling anything.", "Refresh package metadata and install only from approved repositories or the official project distribution path.", "Check disk usage and logs without exposing secrets. Use journalctl or application logs for the relevant service when authorized.", "Test whether the problem is limited to one user, one shell, one virtual environment, or the whole machine.", "Document any package, service, permission, or configuration change so it can be reversed."),
        ("Treat sudo as administrative power; understand a command before running it.", "Never paste commands from untrusted sources into a privileged shell.", "Do not expose /etc/shadow, private keys, tokens, or full environment variables in tickets.", "Do not recursively delete files or change permissions on broad paths without an approved recovery plan."),
        ("Escalate when root access, kernel/driver changes, filesystem repair, encryption, or production service impact is involved.", "Escalate suspected compromise, unauthorized repository changes, or data corruption immediately.", "Include distribution, command, error, logs with secrets removed, and the smallest reproducible test."),
        (SOURCES["linux"], "https://ubuntu.com/desktop/docs/en/latest/tutorial/the-linux-command-line-for-beginners/"),
        ("Commands and service names vary across distributions. This document does not authorize changes to managed Linux hosts.", "Ubuntu documentation is used for command-line safety context; adapt instructions to the approved distribution runbook."),
    ),
    TechnicalDocument(
        "TECH-WEB-010", "Browser_Troubleshooting.pdf", "Browser Troubleshooting", "A browser-neutral sequence for page errors, login loops, broken web applications, slow rendering, and extension conflicts.",
        ("A page will not load or displays an outdated version.", "One browser fails while another works.", "A login loop, blank page, certificate warning, or blocked download appears.", "The browser is slow, crashes, or behaves differently in a private window."),
        ("Network/DNS/proxy, stale cache/cookies, extension conflict, browser version, or service outage.", "Incorrect system time, blocked third-party content, account policy, or certificate trust issue.", "A site-specific bug or a browser profile that needs repair."),
        ("Test another approved website and another browser or private window to identify whether the issue is site, browser, account, or network specific.", "Check the address carefully and confirm the system date/time is correct. Do not bypass a certificate warning for company systems.", "Refresh once, then clear only the affected site's cache/cookies where possible. Expect sign-in state to be lost.", "Disable or troubleshoot extensions one at a time, especially ad blockers, password managers, and developer tools that modify page behavior.", "Update the browser through the approved channel and restart it. Check whether the problem is still reproducible.", "Capture console/network diagnostics only when instructed; redact tokens, cookies, and personal data.", "If a web app is business-critical, use the approved alternate access method and record the time and scope."),
        ("Never share session cookies, saved passwords, or private browsing history.", "Do not install extensions from unknown publishers.", "Do not ignore certificate, malware, or download warnings to complete a task.", "Clearing all browser data can remove saved sessions and locally stored work; get user confirmation first."),
        ("Escalate when multiple users report the same service problem, a certificate/security warning appears, or a business-critical workflow is blocked.", "Escalate after alternate-browser testing fails and the issue appears account, proxy, or service related.", "Include browser/version, URL domain without sensitive query parameters, time, error text, and alternate-browser result."),
        (SOURCES["browser"], SOURCES["windows"]),
        ("The Mozilla reference is used for general diagnostic concepts such as cache clearing and Troubleshoot Mode; browser menus differ by product.", "A private window is a diagnostic comparison, not a security control for sensitive work."),
    ),
)


PRIORITIES = (
    ("Critical", "Company-wide service outage", "15 minutes"),
    ("High", "Employee unable to perform essential work", "1 hour"),
    ("Medium", "Partial disruption with an available workaround", "4 hours"),
    ("Low", "General requests and non-urgent issues", "24 hours"),
)


POLICY_DOCUMENTS = (
    PolicyDocument(
        "POLICY-IT-001", "Company_IT_Policy.pdf", "Company IT Policy", "A fictional demonstration policy describing how TechNova Solutions employees use, protect, and request support for company technology.",
        ("TechNova Solutions provides managed devices, accounts, software, and networks for authorized business use.", "Employees must protect credentials, follow acceptable-use rules, install software only through approved channels, and report suspected security events promptly.", "Company data must remain in approved systems and storage locations. Personal devices or services may be used only when explicitly approved.", "The IT team may apply updates, security controls, and remote support with notice where practical and with respect for applicable privacy requirements."),
        ("Report lost devices, suspected phishing, malware, accidental disclosure, or unauthorized access immediately; do not wait for a routine ticket.", "Use the support process for normal incidents and requests. A support ticket is created only after the requester confirms the summary, impact, and priority.", "The requester must provide enough context to reproduce the issue while excluding passwords, MFA codes, private keys, and unnecessary personal data.", "Support may ask the requester to test a workaround, but the requester may decline changes that would risk data or business continuity."),
        ("Critical events are routed to the incident lead and relevant service owner; High events are escalated to the service owner when essential work is blocked.", "Medium issues follow the standard queue and Low requests are scheduled around operational work.", "If a user is unsure whether an event is security-related, treat it as urgent and contact the security/IT channel using the approved method."),
    ),
    PolicyDocument(
        "POLICY-IT-002", "Password_Reset_Policy.pdf", "Password Reset Policy", "A fictional demonstration policy for safe password and account recovery at TechNova Solutions.",
        ("Password resets verify identity before access is restored and never disclose an existing password.", "Self-service reset is preferred when available. Support-assisted resets require the approved identity-verification process.", "Temporary credentials must be changed at first sign-in and must not be shared through chat, email, or a ticket.", "MFA enrollment and recovery methods must be kept current; bypasses require security approval."),
        ("The employee reports the account or sign-in symptom without sending a password, recovery code, or MFA approval.", "The support agent confirms identity using approved factors, checks for lockout or service incident, and issues the minimum recovery action.", "The employee signs in through the official portal, changes the temporary secret, and confirms access to the required service.", "If compromise is suspected, preserve evidence, revoke active sessions where authorized, and route to security rather than treating it as a routine reset."),
        ("A suspected compromise is Critical or High based on scope and business impact; do not wait for the normal response window.", "Repeated verification failure, impossible travel, unexpected MFA prompts, or multiple affected accounts are escalated to security.", "A support ticket may be created only after the employee confirms the ticket summary and agrees that it contains no secret values."),
    ),
    PolicyDocument(
        "POLICY-IT-003", "Ticket_Escalation_Policy.pdf", "Ticket Escalation Policy", "A fictional demonstration policy defining when TechNova Solutions support tickets move to specialist teams, incident leadership, or security.",
        ("Escalation is based on impact, urgency, risk, dependency, and elapsed response target—not on requester seniority.", "The first-line analyst records symptoms, scope, tests completed, workaround status, and the service or asset involved.", "A ticket retains one owner while specialists are engaged; handoffs include a clear next action and customer communication owner.", "The requester is told when priority, owner, or expected next update changes."),
        ("Escalate a Critical ticket to the incident lead immediately and coordinate a status update at the cadence defined by the incident lead.", "Escalate High tickets when essential work remains blocked after first-line checks, when a workaround fails, or when a service owner is required.", "Escalate security indicators to security operations; escalate vendor defects to the service owner with logs and reproducible steps.", "De-escalation requires evidence that scope and impact have reduced and should be documented in the ticket."),
        ("Before creating a ticket, the support agent summarizes the issue, impact, proposed priority, and information to be recorded; the user must explicitly confirm.", "If the user does not confirm, provide troubleshooting guidance and do not create the ticket.", "Emergency security or company-wide incident handling may use the approved emergency channel first, with a ticket created by the incident team under its response procedure."),
    ),
    PolicyDocument(
        "POLICY-IT-004", "Ticket_Priority_Guidelines.pdf", "Ticket Priority Guidelines", "A fictional demonstration policy that standardizes TechNova Solutions ticket priority decisions and response targets.",
        ("Priority measures business impact and urgency, not inconvenience alone. The support agent may recommend a priority, but the user confirms the ticket summary before creation.", "Priority can change when scope, workaround availability, or business impact changes.", "Response time means the target for an initial human response; it is not a promise that resolution will occur within that time.", "The service owner may declare an incident when multiple related tickets indicate a common outage."),
        ("Critical: Company-wide service outage; target response time 15 minutes.", "High: Employee unable to perform essential work; target response time 1 hour.", "Medium: Partial disruption with an available workaround; target response time 4 hours.", "Low: General requests and non-urgent issues; target response time 24 hours.", "When uncertain, document the observed impact and choose the lowest priority that accurately reflects the current evidence, then escalate if impact grows."),
        ("A Critical or High ticket is escalated when the target response is at risk, scope expands, or the workaround is unsafe or unavailable.", "A Medium or Low ticket is escalated when it becomes business-critical, repeats across users, or requires a privileged or vendor action.", "The user receives the proposed priority and response target and must confirm before the ticket is created."),
    ),
    PolicyDocument(
        "POLICY-IT-005", "Employee_IT_Onboarding.pdf", "Employee IT Onboarding", "A fictional demonstration onboarding policy for provisioning secure access and support at TechNova Solutions.",
        ("Onboarding requests are submitted by an authorized manager or HR workflow before the start date.", "Access is provisioned according to role, least privilege, location, employment status, and approved start date.", "New employees complete security awareness, MFA enrollment, device setup, and support-channel orientation.", "Access changes and exceptions are documented so they can be reviewed and removed when no longer needed."),
        ("The manager confirms role, start date, location, equipment needs, applications, and cost-center or approval data.", "IT prepares the device, applies updates and security controls, creates or links the identity, and confirms MFA enrollment without handling the user's private authentication factors.", "The employee completes first sign-in, validates core tools, receives the support process, and confirms that essential work can begin.", "Missing equipment, access, or a blocked first-day workflow is tracked using the agreed ticket priority after the employee or manager confirms the ticket details."),
        ("A company-wide onboarding platform outage is Critical; a new employee unable to perform essential work is High.", "Access requests that require security, finance, legal, or application-owner approval are escalated to that owner.", "IT must not create an onboarding issue ticket from a verbal assumption alone; the requester confirms the ticket summary, affected employee, impact, and priority."),
    ),
)


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("ResolveTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=22, leading=27, textColor=colors.HexColor("#102a43"), alignment=TA_CENTER, spaceAfter=10),
        "subtitle": ParagraphStyle("ResolveSubtitle", parent=base["Normal"], fontSize=10, leading=14, textColor=colors.HexColor("#486581"), alignment=TA_CENTER, spaceAfter=18),
        "h1": ParagraphStyle("ResolveH1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=colors.HexColor("#0f766e"), spaceBefore=10, spaceAfter=5),
        "body": ParagraphStyle("ResolveBody", parent=base["BodyText"], fontSize=9.4, leading=13, textColor=colors.HexColor("#243b53"), spaceAfter=6),
        "small": ParagraphStyle("ResolveSmall", parent=base["BodyText"], fontSize=8, leading=10, textColor=colors.HexColor("#627d98"), spaceAfter=4),
        "footer": ParagraphStyle("ResolveFooter", parent=base["Normal"], fontSize=7.5, textColor=colors.HexColor("#829ab1"), alignment=TA_CENTER),
    }


def footer(canvas, document):
    canvas.saveState()
    canvas.setStrokeColor(colors.HexColor("#d9e2ec"))
    canvas.line(0.65 * inch, 0.55 * inch, 7.85 * inch, 0.55 * inch)
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(colors.HexColor("#829ab1"))
    canvas.drawString(0.65 * inch, 0.36 * inch, "ResolveAI knowledge base · demonstration content")
    canvas.drawRightString(7.85 * inch, 0.36 * inch, f"Page {document.page}")
    canvas.restoreState()


def document_template(path: Path) -> BaseDocTemplate:
    document = BaseDocTemplate(str(path), pagesize=LETTER, leftMargin=0.68 * inch, rightMargin=0.68 * inch, topMargin=0.62 * inch, bottomMargin=0.72 * inch, title=path.stem, author="ResolveAI")
    frame = Frame(document.leftMargin, document.bottomMargin, document.width, document.height, id="main")
    document.addPageTemplates([PageTemplate(id="resolve", frames=frame, onPage=footer)])
    return document


def bullet_list(items: Iterable[str], style) -> ListFlowable:
    return ListFlowable([ListItem(Paragraph(item, style), leftIndent=10) for item in items], bulletType="bullet", start="circle", leftIndent=14, bulletFontName="Helvetica", bulletFontSize=7, bulletColor=colors.HexColor("#0f766e"))


def numbered_list(items: Iterable[str], style) -> ListFlowable:
    return ListFlowable([ListItem(Paragraph(item, style), leftIndent=12) for item in items], bulletType="1", leftIndent=18, bulletFontName="Helvetica", bulletFontSize=8, bulletColor=colors.HexColor("#0f766e"))


def add_header(story, doc_id: str, title: str, category: str, fictional: bool, s):
    story.extend([Spacer(1, 0.2 * inch), Paragraph(title, s["title"]), Paragraph(f"Document ID: {doc_id} · Category: {category}", s["subtitle"])])
    if fictional:
        story.append(Paragraph("FICTIONAL DEMONSTRATION POLICY — TechNova Solutions", ParagraphStyle("fiction", parent=s["small"], textColor=colors.HexColor("#b45309"), alignment=TA_CENTER, fontName="Helvetica-Bold")))
    story.append(Spacer(1, 0.08 * inch))


def build_technical(doc: TechnicalDocument) -> None:
    s = styles()
    path = TECHNICAL_DIR / doc.filename
    story = []
    add_header(story, doc.document_id, doc.title, "technical troubleshooting", False, s)
    story.append(Paragraph("Problem description", s["h1"]))
    story.append(Paragraph(doc.problem, s["body"]))
    story.append(Paragraph("Common symptoms", s["h1"]))
    story.append(bullet_list(doc.symptoms, s["body"]))
    story.append(Paragraph("Possible causes", s["h1"]))
    story.append(bullet_list(doc.causes, s["body"]))
    story.append(Paragraph("Step-by-step troubleshooting", s["h1"]))
    story.append(numbered_list(doc.steps, s["body"]))
    story.append(Paragraph("Safety precautions", s["h1"]))
    story.append(bullet_list(doc.safety, s["body"]))
    story.append(PageBreak())
    story.append(Paragraph("Conditions for escalation", s["h1"]))
    story.append(bullet_list(doc.escalation, s["body"]))
    story.append(Paragraph("Operational notes", s["h1"]))
    story.append(bullet_list(doc.notes, s["body"]))
    story.append(Paragraph("Relevant official documentation references", s["h1"]))
    story.append(Paragraph("These references were reviewed as source context for this original summary. They are not a substitute for TechNova Solutions' internal runbooks or current vendor advisories.", s["body"]))
    for reference in doc.references:
        story.append(Paragraph(reference, s["small"]))
    document_template(path).build(story)


def priority_table(s):
    data = [["Priority", "Definition", "Target response"]] + [list(row) for row in PRIORITIES]
    table = Table(data, colWidths=[0.82 * inch, 4.25 * inch, 1.4 * inch], repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#102a43")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.5),
        ("LEADING", (0, 0), (-1, -1), 11),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#bcccdc")),
        ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#f2f7fb")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def build_policy(doc: PolicyDocument) -> None:
    s = styles()
    path = POLICIES_DIR / doc.filename
    story = []
    add_header(story, doc.document_id, doc.title, "company policy", True, s)
    story.append(Paragraph("Purpose and scope", s["h1"]))
    story.append(Paragraph(doc.purpose, s["body"]))
    story.append(Paragraph("Policy rules", s["h1"]))
    story.append(bullet_list(doc.rules, s["body"]))
    story.append(Paragraph("Standard support priorities", s["h1"]))
    story.append(priority_table(s))
    story.append(Spacer(1, 10))
    story.append(Paragraph("Recommended workflow", s["h1"]))
    story.append(numbered_list(doc.workflow, s["body"]))
    story.append(PageBreak())
    story.append(Paragraph("Escalation and ticket confirmation", s["h1"]))
    story.append(bullet_list(doc.escalation, s["body"]))
    story.append(Paragraph("Required confirmation before ticket creation", s["h1"]))
    story.append(Paragraph("Before creating a support ticket, the support assistant must show the requester: (1) a plain-language issue summary, (2) affected service or device, (3) business impact, (4) proposed priority and target response time, and (5) the information that will be stored. The assistant must ask for an explicit confirmation such as ‘Yes, create this ticket.’ No ticket is created when the requester declines, is uncertain, or has not reviewed the summary.", s["body"]))
    story.append(Paragraph("Source status", s["h1"]))
    story.append(Paragraph("This is a fictional demonstration policy authored for the ResolveAI portfolio project. It is not a real TechNova Solutions policy, legal advice, or an external compliance standard.", s["body"]))
    if doc.references:
        story.append(Paragraph("Reference notes", s["h1"]))
        for reference in doc.references:
            story.append(Paragraph(reference, s["small"]))
    document_template(path).build(story)


def manifest_entry(doc, category: str, fictional: bool, references: tuple[str, ...]):
    return {
        "document_id": doc.document_id,
        "filename": doc.filename,
        "title": doc.title,
        "category": category,
        "source_references": list(references),
        "fictional": fictional,
    }


def main() -> None:
    TECHNICAL_DIR.mkdir(parents=True, exist_ok=True)
    POLICIES_DIR.mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "chroma_db").mkdir(parents=True, exist_ok=True)

    for document in TECHNICAL_DOCUMENTS:
        build_technical(document)
    for document in POLICY_DOCUMENTS:
        build_policy(document)

    entries = [manifest_entry(doc, "technical", False, doc.references) for doc in TECHNICAL_DOCUMENTS]
    entries.extend(manifest_entry(doc, "policies", True, doc.references) for doc in POLICY_DOCUMENTS)
    MANIFEST_PATH.write_text(json.dumps({"generated_by": str(Path(__file__).relative_to(ROOT)), "documents": entries}, indent=2) + "\n", encoding="utf-8")
    print(f"Generated {len(entries)} PDFs in {ROOT / 'knowledge_base'}")
    print(f"Wrote manifest to {MANIFEST_PATH}")


if __name__ == "__main__":
    main()

