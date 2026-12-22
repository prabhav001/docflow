# Prose reads better unwrapped.
# ruff: noqa: E501
"""A small synthetic corpus: 40 short company documents and 20 search queries.

It is made up for demos and for comparing search modes on the same data. It is
far too small to say anything general about search quality.
"""

CORPUS: dict[str, str] = {
    "annual-leave": "Annual leave policy. Full-time staff receive 24 days of paid holiday each calendar year. Up to eight unused days may be carried into the following year and must be taken before 31 March.",
    "sick-leave": "Sick leave policy. Employees who are unwell should notify their manager before 10 am. A medical certificate is required for absences longer than three consecutive days.",
    "parental-leave": "Parental leave policy. New parents are entitled to 26 weeks of paid time away after the birth or adoption of a child, and may return on reduced hours for the first month.",
    "remote-work": "Remote working guideline. Staff may work from home up to three days a week with manager approval. A stable internet connection and a private workspace are expected.",
    "expenses": "Travel and expense policy. Submit claims within 30 days with itemised receipts. Economy class is required for flights under six hours, and hotel stays are capped per night.",
    "procurement": "Procurement procedure. Purchases above the department threshold need three written quotations and approval from finance before a purchase order is raised.",
    "onboarding": "New joiner checklist. On the first day collect your laptop, set up two-factor authentication, and meet your buddy. Complete security training within the first week.",
    "password-policy": "Password standard. Use a passphrase of at least fourteen characters and a password manager. Never reuse work credentials on personal sites, and report suspected compromise immediately.",
    "incident-response": "Security incident response plan. Isolate the affected machine from the network, preserve logs, and page the on-call security engineer. Do not power off the device.",
    "data-retention": "Records retention schedule. Customer invoices are kept for eight years, application logs for ninety days, and job applicant data for six months before deletion.",
    "backup-restore": "Backup and recovery runbook. The database is snapshotted every night and write-ahead logs are shipped continuously. A restore drill is performed every quarter.",
    "deploy-runbook": "Release runbook. Deployments go out through the pipeline after review. If the error rate rises, roll back to the previous version by reverting the change in the configuration repository.",
    "oncall": "On-call handbook. Acknowledge pages within fifteen minutes. Hand over open issues at the Monday rotation meeting and write a blameless review after every serious outage.",
    "api-errors": "Payment API troubleshooting. Error ERR-4012 means the card issuer declined the charge. Error ERR-5031 indicates the upstream gateway timed out and the request can be retried safely.",
    "invoice-7781": "Invoice INV-2026-7781 from Northwind Supplies for 40 ergonomic chairs. Payment is due within 45 days of delivery to the Pune office.",
    "invoice-9034": "Invoice INV-2026-9034 from Contoso Cloud for compute and storage usage in November. Payment is due on receipt and is charged to the platform team cost centre.",
    "lease": "Office lease agreement summary. The tenancy runs for five years with a break clause after thirty-six months. Six months written notice is needed to terminate early.",
    "nda": "Mutual non-disclosure agreement. Each party must keep shared information secret for three years after the discussions end and may only disclose it to staff who need it.",
    "warranty": "Product warranty terms. Manufacturing defects are covered for two years from the date of purchase. Damage caused by drops, liquids or unauthorised repair is excluded.",
    "returns": "Customer returns policy. Unused items can be sent back within 30 days for a refund to the original payment method. Opened software licences cannot be refunded.",
    "bearing-failure": "Maintenance report on compressor unit C-12. The drive-end bearing seized after prolonged vibration and overheating. Lubrication intervals had been missed twice.",
    "pump-inspection": "Quarterly inspection of cooling water pumps. Seals are in good condition, flow rate is within tolerance, and one impeller shows early signs of cavitation wear.",
    "fire-drill": "Fire evacuation procedure. Leave by the nearest stairwell, never use the lifts, and gather at the assembly point in the north car park for a head count.",
    "first-aid": "Workplace first aid. Trained first aiders are listed beside each kitchen. The defibrillator is mounted next to reception on the ground floor.",
    "q3-results": "Third quarter business review. Revenue grew eleven percent on stronger subscription renewals, while hardware margins narrowed because of higher component costs.",
    "q4-forecast": "Fourth quarter forecast. Sales pipeline is healthy but two enterprise renewals are at risk. Hiring will slow until the renewals are signed.",
    "marketing-plan": "Marketing plan for the spring launch. Budget is split between search advertising, a developer conference sponsorship and a webinar series aimed at existing customers.",
    "churn-analysis": "Customer retention study. Accounts that never completed setup were four times more likely to cancel within ninety days. A guided setup call reduced cancellations.",
    "performance-review": "Appraisal cycle guide. Self-assessments open in February, calibration happens in March, and salary changes take effect from April.",
    "learning-budget": "Professional development allowance. Each person can spend a yearly amount on courses, books and conferences. Certification exam fees are reimbursed after passing.",
    "code-review": "Code review standard. Keep changes small, respond within one working day, and require one approval. Tests must cover the behaviour being changed.",
    "architecture": "Service design note. Requests are accepted quickly and heavy work is placed on a queue so that workers can scale independently of the web tier.",
    "accessibility": "Accessibility statement. The product targets WCAG 2.2 level AA, supports keyboard-only navigation and is tested with screen readers before release.",
    "privacy-notice": "Privacy notice. Users can ask for a copy of their personal information or its erasure. Requests are answered within one month.",
    "vendor-security": "Supplier security questionnaire. Vendors handling customer data must encrypt it at rest and in transit and notify us of a breach within 24 hours.",
    "cafeteria": "Canteen menu and hours. Breakfast is served from eight to ten and lunch from twelve to two. Vegetarian and vegan options are available daily.",
    "parking": "Parking rules. Register your vehicle number with facilities. Visitor bays near the main gate must be booked a day in advance.",
    "shuttle": "Staff shuttle timetable. Buses leave the metro station every twenty minutes between eight and ten in the morning and return from six in the evening.",
    "gifts": "Gifts and hospitality policy. Presents from suppliers above a small token value must be declined or declared to the compliance officer.",
    "whistleblowing": "Speak-up policy. Concerns about misconduct can be raised anonymously through the ethics hotline without fear of retaliation.",
}

# (query, expected document). A mix of paraphrases, exact identifiers and plain wording.
QUERIES: list[tuple[str, str]] = [
    ("how many vacation days can I roll over", "annual-leave"),
    ("do I need a doctor's note when ill", "sick-leave"),
    ("time off after having a baby", "parental-leave"),
    ("can I work from my house", "remote-work"),
    ("getting money back for a business trip", "expenses"),
    ("what should I do if a laptop is hacked", "incident-response"),
    ("how long do we keep log files", "data-retention"),
    ("undo a bad release", "deploy-runbook"),
    ("ERR-5031", "api-errors"),
    ("INV-2026-7781", "invoice-7781"),
    ("cloud bill for November", "invoice-9034"),
    ("ending the office rental early", "lease"),
    ("is water damage covered", "warranty"),
    ("why did the compressor break down", "bearing-failure"),
    ("where do we meet during an evacuation", "fire-drill"),
    ("why are customers cancelling", "churn-analysis"),
    ("when are pay rises applied", "performance-review"),
    ("WCAG 2.2", "accessibility"),
    ("report unethical behaviour without giving my name", "whistleblowing"),
    ("accepting presents from a vendor", "gifts"),
]

SCANNED_NOTES = [
    f"Delivery note DN-{1000 + i}: {item} received at the warehouse."
    for i, item in enumerate(
        [
            "12 monitors",
            "30 headsets",
            "4 servers",
            "200 notebooks",
            "15 docking stations",
            "8 projectors",
            "60 access cards",
            "3 printers",
            "25 keyboards",
            "6 whiteboards",
        ]
    )
]
