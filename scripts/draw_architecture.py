"""Export the precise logical architecture as a standalone SVG."""
from html import escape
from pathlib import Path

root = Path(__file__).resolve().parents[1]
elements = ['<svg xmlns="http://www.w3.org/2000/svg" width="1180" height="900" viewBox="0 0 1180 900">',
'''<defs><marker id="arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8" fill="#475569"/></marker></defs>''',
'<rect width="1180" height="900" fill="white"/>']


def text(x, y, value, size=16, weight="normal", anchor="start", color="#16283b"):
    elements.append(f'<text x="{x}" y="{y}" font-family="Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{color}">{escape(value)}</text>')


def box(x, y, title, lines, width=240, height=90):
    elements.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="8" fill="#f1f5f9" stroke="#8799ad"/>')
    text(x+15, y+29, title, 18, "bold")
    for index, line in enumerate(lines):
        text(x+15, y+54+index*21, line, 14)


def arrow(path, label=None, x=0, y=0):
    elements.append(f'<path d="{path}" fill="none" stroke="#475569" stroke-width="2" marker-end="url(#arrow)"/>')
    if label:
        text(x, y, label, 13)


text(40, 44, "AWS Security Controls and Monitoring", 28, "bold")
text(40, 74, "Logical architecture for one AWS account and Region", 17)
elements.append('<rect x="25" y="110" width="1130" height="600" rx="12" fill="none" stroke="#a8b6c5"/>')
text(45, 139, "AWS lab account", 16, "bold")
box(50, 180, "Test S3 bucket", ["Four public access restrictions", "Empty bucket for testing"])
box(330, 180, "AWS CloudTrail", ["Records management actions", "Bucket and network changes"])
box(610, 180, "Amazon EventBridge", ["Successful bucket setting writes", "Account, Region, bucket filter"])
box(890, 345, "Response Lambda", ["Check current resource state", "Restore S3 restrictions"], width=240, height=100)
arrow("M290 225 H330")
arrow("M570 225 H610")
arrow("M850 225 H1010 V345")
arrow("M1010 345 V155 H170 V180", "Verified S3 restoration", 485, 169)
elements.append('<rect x="40" y="326" width="260" height="140" rx="8" fill="#fff" stroke="#8799ad" stroke-dasharray="5,4"/>')
text(55, 350, "Dedicated lab VPC", 15, "bold")
box(50, 362, "Test security group", ["Unattached to workloads", "Public SSH test rule"], height=90)
box(330, 362, "AWS Config", ["Continuous recording", "Restricted SSH evaluation"])
box(610, 362, "Amazon EventBridge", ["NON_COMPLIANT for test group", "Rule and resource filter"])
arrow("M290 407 H330")
arrow("M570 407 H610")
arrow("M850 407 H890")
box(50, 575, "Audit S3 bucket", ["CloudTrail and Config records", "Retained by default at cleanup"])
box(330, 575, "Amazon CloudWatch", ["Response logs and timestamps", "Function error alarm"])
box(610, 575, "DynamoDB", ["Processed event ids", "Retry and duplicate tracking"])
box(890, 575, "Amazon SNS", ["Remediation and network alerts", "Function error notifications"])
arrow("M450 270 V300 H30 V620 H50")
arrow("M170 362 V313 H420 V270", "API activity", 220, 329)
arrow("M330 430 H315 V535 H170 V575")
arrow("M930 445 V505 H450 V575")
arrow("M970 445 V530 H730 V575")
arrow("M1050 445 V575")
text(885, 553, "Publish checked results", 13)
arrow("M570 625 H590 V700 H1010 V665", "Error alarm", 670, 694)
box(890, 715, "Your email inbox", ["Confirm subscription", "Capture actual receipt time"], height=80)
arrow("M1010 665 V715")
text(45, 847, "CloudFormation defines resources and IAM roles. Runtime mutations are limited to the test bucket.", 16)
text(45, 874, "Event filters and current-state checks reduce unnecessary alerts. Live AWS tests establish actual outcomes.", 15)
elements.append('</svg>')
(root / "docs/architecture.svg").write_text("\n".join(elements), encoding="utf-8")
