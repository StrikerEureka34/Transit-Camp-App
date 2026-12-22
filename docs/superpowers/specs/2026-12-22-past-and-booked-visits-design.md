# Past visits, booked visits and Register for someone on record

Approved in conversation on 22 Dec 2026 ("yes works start implementing it").

## Why

While using the app: after a scan, there was no way to add a visit that already happened
(never entered) or one that is coming. And on Register, a number already on record only
showed up at save time, and the typed visit was lost.

## What

1. **Add past visit**, on a person's page and on the Arrival screen. The usual visit form plus
   Left on and Travelled by. Both dates today or earlier; Left on is needed.
2. **Book a visit**, same places. Coming on, Down or Up, Came by, Type of move, Expected to
   leave, Remark. A booking holds no bed: the bed is picked on arrival, as now.
   - Bookings are listed on a **Coming** screen, soonest first. A date that has passed shows
     "Not arrived". Edit and Delete booking from there or from the person's page.
   - When the person arrives (scan, Arrival screen), the booking's choices are filled in.
     Save arrival turns the booking into the visit.
3. **Register, number on record**: leaving the Army No box looks it up and offers Fill in.
   Fill in puts in their details and the visit choices (booking first, else their history).
   Register then adds a visit to that record and saves changed details. Someone in camp now
   gets "Open their page" instead.

## Rules

- Visits are ordered by when they happened (arrival date and time), not by when typed.
  Every "latest visit" (Search, Last here, the Down or Up guess) follows that.
- Two visits of one person cannot overlap. A plain data error, so it stops the save.
- A booking is not a visit: it stays out of In camp, beds, To enter and reports.
- A booking date in the past is refused (use Add past visit). One booking per person per day.
- Deleting a person's record deletes their bookings too.
- The activity log gets the record ID only, never a name.

## Approaches considered

- Bookings as visits with a flag: every list that means "in camp" would need to skip them.
  Rejected. A separate bookings table keeps them out of everything by default.
- Register for someone on record: jump to the Arrival screen, or fill in Register in place.
  The user asked to fill in place, so the typed visit is kept.

## Left out

- Bookings for people never registered (from a movement order). Add when asked.
- Bookings in Excel export and reports.
- User guide: to be updated later, at the user's request.
