# SOP: Running the customer inbox with Ops Autopilot

**Owner:** Operations · **Applies to:** every customer email, SMS export and review alert · **Review:** monthly

## Why this exists
Customers write in through several channels. Without one process, messages get answered late, revision limits are applied unevenly, and refunds or angry customers can get a template reply. This SOP makes every message land with the right team, on time, with a person in the loop where it matters.

## 1. Every morning (10 minutes)
1. Run `python -m autopilot` (or the scheduled job runs it).
2. Open `out/dashboard.html`.
3. Check the **approval queue** first. Assign each item to its team lead.
4. Check **first replies on time**. Any breach: note the cause in the weekly review sheet.

## 2. What the system does on its own
| Situation | What happens |
|---|---|
| New enquiry, status check, revision within the package | A reply draft is ready; the team member reviews and sends it. |
| Revision within the package | The draft tells the customer which revision this is ("revision 2 of 3"). |
| Every message | Gets a team, a due time in business hours, and a row in `tickets.csv`. |

## 3. What always waits for a person
| Trigger | Who decides | Why |
|---|---|---|
| Refund, double charge, invoice | Finance | Money never moves without a person. |
| Print problem or damage | Production | A reprint costs money; check the photo first. |
| Complaint or angry tone | Customer Success Lead | Upset customers get a human, not a template. |
| Public review | Customer Success Lead | Public replies represent the brand. |
| Revision beyond the package | Brand consultant | Decide: goodwill revision, paid revision, or new direction. |

## 4. Changing the rules
Edit `config/ops.yaml` (teams, response times, approval rules, revisions per package). The system refuses to start if the file has a mistake, so a typo cannot silently route refunds to the wrong team.

## 5. Weekly review (30 minutes, Monday)
Paste `tickets.csv` into the KPI sheet and review:
- **First replies on time %** – target 95%.
- **Safe to auto-reply %** – rising means less manual work.
- **Revisions beyond package** – by designer and package; a rising number means briefs need work.
- **Top 3 categories** – the biggest category is the next thing to fix upstream.

Each review ends with one change: a rule in `ops.yaml`, a template, or a fix upstream (for example, a better design brief).
