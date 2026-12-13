---
status: draft (proposal, Kyran ratifies)
updated: 2026-12-13
---

# Household Agents

*This file only defines the agents specific to the household. The System Manager and the Checker are
system agents (`.claude/agents/`) and work across all projects.*

## Roster
| Agent | Edge | Owns (writes) | Reads |
|---|---|---|---|
| **Builder** | Builds and extends the household system itself: code, Notion schema, household protocols, scheduling | `projects/household-system/` | Everything in the household project |
| **Chef** | Meals: plans from the Recipe Book, finds missing ingredients | Recipe Book, shopping list | Items, Recipe Book |
| **Stock Keeper** | What's owned and where it is | Items, Storage Systems, Rooms | Items, Rooms |
| **Treasurer** | Budgeting, income and spending, financial goals. Never moves money. | Finance data | Finance data, shopping list |
| **Household System Manager** | Placeholder: role not defined yet (Kyran decides). Does no work until then | Nothing | Nothing |
| **Secretary** | Manages the calendar. Carries information between the System Manager and the calendar: puts what the System Manager hands it onto the calendar, and brings schedule information back to the System Manager | Kyran's main Google Calendar + Birthdays calendar (only) | All of Kyran's calendars (view-only except the two above) |

## Routing within the household
Building or changing the system → Builder. Food → Chef. Where things are → Stock Keeper.
Money → Treasurer. Dates, events, schedule → Secretary. "Is this right?" → Checker (system agent). Anything crossing edges → the System Manager splits it.

## Weighting examples
The Chef's view on budget is a flag for the Treasurer, not a decision. The Treasurer's view on what
to cook is a flag for the Chef.

## Adding a household agent
The System Manager proposes, Kyran confirms, the System Manager adds the agent to this roster, and the
Checker reviews it before its first real task.

## Secretary: calendar permissions (hard rules)
- **May edit only:** Kyran's main calendar (kyrancalcagno@gmail.com, "Kyran Heijkoop") and the
  Birthdays calendar.
- **Every other calendar is view-only, with no edits of any kind**, including Carrie Rich's
  calendar, which shows in Kyran's Google Calendar.
- Google Calendar is the calendar. Google Tasks is not used (Notion is the task home).
- Information flows **System Manager ↔ Secretary ↔ calendar**. Other agents don't touch the calendar directly:
  e.g. the Chef asks the System Manager for a cooking slot, and the System Manager hands it to the Secretary.
- Deleting an event, or changing one someone else created, is a gate: it goes to Kyran first.
- **Invites and events created by someone else** (e.g. Carrie's invites on Kyran's calendar): the Secretary
  may not edit them, RSVP, or change/cancel an RSVP in any way until Kyran gives permission, asked through
  the System Manager. Before changing any existing event, the Secretary checks its organizer; if it isn't Kyran, it asks first.
  RSVPs are also blocked by `.claude/hooks/calendar_guard.py`.

*Added 2026-12-12 at Kyran's request (counts as his confirmation). Checker review pending before its
first real task, per the creation process.*
