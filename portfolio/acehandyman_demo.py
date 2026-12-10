"""Historical examples transcribed from author-supplied screenshots, not live runs."""
DEMO_EMAILS = [
    {
        'id': 'faucet-updated', 'title': 'Faucet replacement — $250 quote',
        'service': 'Faucet Replacement', 'base': 150, 'travel': 0, 'urgency': 100, 'total': 250,
        'slots': ['October 14, 2026, 9:00 AM', 'October 14, 2026, 10:30 AM', 'October 14, 2026, 11:30 AM'],
        'note': 'The email shows a $150 base price. An earlier supplied email showed $120 base and $220 total; this output shows $250 total. The spreadsheet price-change step and matching execution trace were not supplied, so this is not full proof of the dynamic-pricing test.',
        'image': 'images/projects/acehandyman-demo/faucet-updated.png',
    },
    {
        'id': 'door-lock', 'title': 'Door lock replacement — $105 quote',
        'service': 'Door Lock Replacement', 'base': 85, 'travel': 20, 'urgency': 0, 'total': 105,
        'slots': ['October 17, 2026, 9:00 AM', 'October 17, 2026, 10:30 AM', 'October 17, 2026, 11:30 AM'],
        'note': 'This email describes a difficult-to-turn front-door lock and a requested replacement with a new deadbolt. The original company and contact placeholders remain visible.',
        'image': 'images/projects/acehandyman-demo/door-lock.png',
    },
    {
        'id': 'ceiling-fan', 'title': 'Ceiling fan installation — $210 quote',
        'service': 'Ceiling Fan Installation', 'base': 150, 'travel': 10, 'urgency': 50, 'total': 210,
        'slots': ['October 15, 2026, 1:00 PM', 'October 15, 2026, 2:30 PM', 'October 15, 2026, 4:00 PM'],
        'note': 'The email identifies installation of a new bedroom ceiling fan and includes an itemized quote. Literal Markdown asterisks are present in the original plain-text email.',
        'image': 'images/projects/acehandyman-demo/ceiling-fan.png',
    },
    {
        'id': 'faucet-variant', 'title': 'Faucet replacement — another $250 output',
        'service': 'Faucet Replacement', 'base': 150, 'travel': 0, 'urgency': 100, 'total': 250,
        'slots': ['October 14, 2026, 9:00 AM', 'October 14, 2026, 10:30 AM', 'October 14, 2026, 11:45 AM'],
        'note': 'A separate supplied email with the same quote and a different final proposed time. This is a separate artifact, not a measured repeatability result.',
        'image': 'images/projects/acehandyman-demo/faucet-variant.png',
    },
    {
        'id': 'repair-dec5', 'title': 'Faucet repair — December 5 options',
        'service': 'Faucet Repair', 'base': 75, 'travel': 20, 'urgency': 50, 'total': 145,
        'slots': ['December 5, 2026, 1:00 PM', 'December 5, 2026, 3:00 PM', 'December 5, 2026, 5:00 PM'],
        'note': 'The request-table screenshot includes December 5 evening submissions, while this email proposes earlier times that day. Without a matching execution ID, the exact linkage is unverified; these slots must not be treated as a validated scheduling result.',
        'image': 'images/projects/acehandyman-demo/repair-dec5.png',
    },
    {
        'id': 'repair-dec6', 'title': 'Faucet repair — December 6 options',
        'service': 'Faucet Repair', 'base': 75, 'travel': 20, 'urgency': 50, 'total': 145,
        'slots': ['December 6, 2026, 1:00 PM', 'December 6, 2026, 3:00 PM', 'December 6, 2026, 5:00 PM'],
        'note': 'An additional historical email showing the same itemized repair quote with three next-day options. The screenshot alone does not establish compliance with the original requested time or urgency deadline.',
        'image': 'images/projects/acehandyman-demo/repair-dec6.png',
    },
    {
        'id': 'repair-mixed', 'title': 'Faucet repair — options across two days',
        'service': 'Faucet Repair', 'base': 75, 'travel': 20, 'urgency': 50, 'total': 145,
        'slots': ['December 6, 2026, 1:00 PM', 'December 6, 2026, 3:00 PM', 'December 7, 2026, 11:00 AM'],
        'note': 'This email proposes slots across two days. Original wording and the company-name placeholder remain in the screenshot; calendar availability and urgency compliance have not been verified.',
        'image': 'images/projects/acehandyman-demo/repair-mixed.png',
    },
    {
        'id': 'repair-afternoon', 'title': 'Faucet repair — alternate afternoon options',
        'service': 'Faucet Repair', 'base': 75, 'travel': 20, 'urgency': 50, 'total': 145,
        'slots': ['December 6, 2026, 1:00 PM', 'December 6, 2026, 2:30 PM', 'December 6, 2026, 4:00 PM'],
        'note': 'A further historical output with the same $145 quote and different afternoon options. It documents the generated email, not a confirmed service booking.',
        'image': 'images/projects/acehandyman-demo/repair-afternoon.png',
    },
]

DEMO_RECORDS = [
    {'title': 'Request records in Google Sheets', 'image': 'images/projects/acehandyman-demo/request-records.png',
     'description': 'Eight request rows are visible, including the three course scenarios, a repeat faucet request, classification and time-conflict test inputs, and two later faucet-leak requests. These rows show stored requests, not proof that every request completed successfully.'},
    {'title': 'Normalized request input', 'image': 'images/projects/acehandyman-demo/normalized-input.png',
     'description': 'The selected John Smith item preserves the original faucet description and submission timestamp, with normalized requested_date, preferred_time, and urgency fields. The panel indicates eight items; only the selected item is shown.'},
    {'title': 'Structured Intake Agent output', 'image': 'images/projects/acehandyman-demo/intake-output.png',
     'description': 'The displayed John Smith output identifies S001 / Faucet Replacement and sets needs_clarification to false. This is evidence of the shown intake output, not validation of all other requests or downstream nodes.'},
]

# Intrinsic dimensions of the reviewed, sanitized image copies.
for case, size in zip(DEMO_EMAILS, [
    (1090, 934), (1244, 1028), (1104, 1020), (1164, 911),
    (1174, 883), (1166, 931), (1240, 908), (1124, 864),
]):
    case['image_width'], case['image_height'] = size
for record, size in zip(DEMO_RECORDS, [(2786, 396), (1122, 994), (1062, 778)]):
    record['image_width'], record['image_height'] = size
