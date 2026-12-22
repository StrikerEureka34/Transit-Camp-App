# Scan button, tick-box filters, smoother screens

Agreed in conversation on 22 Dec 2026.

## Why

Using the app: scanning only worked from In camp, the Show filter took one choice, and
screens still came "one by one" at first.

## 1. Tick-box filters

- The Show box on In camp and on Search becomes a drop-down with tick boxes, in kinds:
  - In camp: Register (Down, Up), Leaving (Overdue, Due today), Rank (Officers, JCOs, Other ranks),
    Bed (No bed, Sharing a bed, In each building).
  - Search: Where (In camp now, Left), Rank (Officers, JCOs, Other ranks).
- Within a kind a person matches any tick; across kinds they must match all.
  Down + Up shows both; Down + Overdue shows only overdue Down people.
- Ticking applies at once; the list stays open until a click outside or Escape. Clear unticks all.
- The box reads the ticked choices ("Down, Overdue"), or "Everyone". The heading keeps
  "Show (5 of 40)". Print this list puts the ticked choices in its heading.

## 2. Scan button

- A "Scan" button in the top menu (a word, not an icon: plain style). It opens a small box with
  the cursor ready. A full label scan opens at once; a typed Army No opens on Enter.
- On record and in camp: their page, with a 5 second note saying why you landed there.
- On record and not in camp: Register, already filled in from their record (and their booking).
- Not on record: Register with the number; a name: Search; an unknown label: says so in the box.
- The In camp scan box does the same.
- Call (stated, not objected to): the Arrival screen goes. Register filled in from a record does
  its job, with Add past visit and Book a visit links and "Last here" / "Booked for".

## 3. Smoother screens (option 1: draw behind, then swap)

- Changing screen: the new screen is laid out and refreshed behind the current one, and only
  swapped in when complete.
- The person's page builds its new content behind the old, then swaps.
- After login, a plain "Opening" cover stays until every screen is laid out.
- The message strip floats over the bottom of the window instead of pushing the screen up.
- Pop-ups are built hidden and appear once, centred, instead of appearing and then jumping.

## Approaches considered (smoothness)

1. Draw behind, then swap. Chosen: plain Tk, no added delay, the trick that already works here.
2. Picture curtain on every click: one change for everything, but adds a delay and can fail.
3. Plain Tk parts everywhere: fastest, but a large change and the look shifts.

## Work split

- Filters: a Sonnet agent in its own worktree (styled_widgets, in_camp_frame, search_frame, tests).
- Scan button, Arrival into Register, smoothness: main session.

## Left out

- Typing a known number into Register still offers Fill in (one click); scans fill in by themselves.
- User guide: later, at the user's request.
