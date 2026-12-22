---
name: overexposed
description: Shows people what a stranger could work out from their own photos before they post them - home address, child's school, routine, when the house is empty - by circling the clues, linking them across several photos, and saving covered copies with the metadata removed. Use this whenever someone is about to post, sell with, or share their own pictures or screenshots and wonders if they are safe, says things like "can I post this", "is there anything private in this photo", "what does my profile give away", "check my listing photos", or worries about doxxing, stalking or burglary. Only for the user's own photos - not for finding where someone else's picture was taken or who is in it.
license: MIT
---

# overexposed

One photo rarely gives someone away. Five do: a street sign in one, a school crest in another, a boarding pass in a third. This skill looks at the user's own photos the way a curious stranger would, shows them the evidence, and gives them copies they can post.

The script `scripts/overexposed.py` (next to this file) handles files, drawing and covering. You do the looking and the reasoning. It needs Python with `pillow` (`uv run scripts/overexposed.py ...` fetches it).

## Before you start

- **The user's own photos only.** The same skill of reading clues can be used to track someone. If the photos seem to belong to somebody else, or the user wants to know where another person lives, works or was, decline that part and offer to check their own. A parent checking photos of their own child is fine.
- **Say once that the photos are read by the AI service they are using now.** If a picture is too sensitive for that, they should not check it this way.

## 1. Prepare

```
python scripts/overexposed.py prepare a.jpg b.jpg c.jpg --out work
```

It reports what the file itself carries (GPS position, date, device), and cuts each photo into enlarged overlapping tiles: `photo-1-r1c1.png`, `photo-1-r1c2.png`... The rulers on their edges show photo pixels.

Several photos together tell more than one. If the user sends a single one, check it, and mention that their last ten posts would show more.

## 2. Look at every tile

Open `photo-N.png` once for the whole scene, then every tile. The clue is nearly always small, at an edge, or reflected in something. For each tile, write what you saw in `looked`, even "plain wall". This is what stops you from judging a photo by its subject.

Look for:

- **Where:** street and shop signs, house numbers, parcel and letter labels, the view from a window, landmarks, bus stops, local number plates, bin or parking notices.
- **Who:** names on badges, mail, diplomas, screens, prescriptions, pet tags, uniforms.
- **Children:** school crests, team shirts, name labels, school papers.
- **When you are out:** calendars, class times, boarding passes, tickets, "two weeks in the sun" in a caption.
- **Keys to something:** house keys (they can be copied from a photo), bar codes and QR codes, card numbers, passwords on notes, screens, vehicle plates.
- **Reflections:** windows, mirrors, glasses, kettles, a switched-off TV.
- **Captions and usernames** the user sent along.

Use `crop` for a closer look at anything you cannot quite read. If you still cannot read it, it is a `guess` or nothing: do not fill in letters.

```
python scripts/overexposed.py crop work/photo-1.png 300 200 700 500 --out work/zoom.png
```

## 3. Join the dots

Ask what each clue adds to the others. A first name on a parcel plus a surname on a boarding pass is a full name. A house number in one photo completes a street sign in another. A return date says how long the house is empty; compare it with today, because a trip that is over needs different advice from one that is coming. These links are the reason to use this skill, so look for them deliberately.

Write `work/report.json`:

```json
{
  "title": "Your 3 photos tell a stranger when your house is empty",
  "summary": "One or two plain sentences on the most serious thing.",
  "lang": "en",
  "findings": [
    { "text": "Your street and house number", "certainty": "certain", "clues": ["sign", "door"] },
    { "text": "You are away for two weeks in August", "certainty": "likely", "clues": ["pass"] }
  ],
  "photos": [
    {
      "name": "Coffee by the window",
      "looked": { "r1c1": "curtain", "r1c2": "street sign outside, readable" },
      "clues": [
        { "id": "sign", "rect": [812, 140, 990, 190], "what": "Street sign through the window", "reveals": "The name of your street.", "cover": true }
      ]
    }
  ]
}
```

- `findings` are what a stranger ends up knowing, worst first. Each one cites the clues behind it. Use `file-1` to cite what photo 1 carries in its metadata.
- `certainty`: `certain` if it is written there, `likely` if it follows from the clues, `guess` if it is only plausible. Being honest here is what makes the serious ones believable.
- **Describe the leak without repeating it.** Write "your street and house number", not the address. The report may be shown around, and it should not become the leak.
- `cover`: `true` for anything that identifies a place, person, routine or key. Use `false` when covering would ruin the photo and the risk is small, and say so in `reveals`. If the clue is the subject itself, suggest another crop or not posting it.
- `rect` is `[x0, y0, x1, y1]` in photo pixels, around the whole clue. Two copies of the same sign are two clues.
- For another language, write the texts in it and add `"ui"` with translations of `certain`, `likely`, `guess`, `before`, `after`, `file`, `inside`, `removed`, `footer`.

## 4. Render, then attack the covered copies

```
python scripts/overexposed.py render work/report.json
```

It refuses to export if a tile was not looked at or a finding has no evidence. Then test the result as if you had never seen the originals: open each `covered-N.jpg` whole, and `check-N.png`, which enlarges every covered spot with its surroundings. When the stakes are high, also run `prepare` on the covered copies and go through the tiles again. Anything still readable goes back into `report.json` with a better `rect`. Repeat until a fresh look gives you nothing new. A block that misses half a word is worse than none, because the user will trust it.

## 5. Hand it over

Give the user the `covered-N.jpg` files (those are for posting) and `report.html` (that one is for them alone: like `marked-N.png`, it shows the original clues). Tell them what still cannot be hidden, such as a front door or a view that neighbours would recognise, or an airport that says "away" by itself. In the chat, say the worst finding in one sentence, how the photos combined to give it, and anything they should do beyond this picture: delete an older post, wait until they are home to post holiday photos, change a lock whose key was visible online.

Never call a photo "safe". Say what you found and covered, and that someone who knows them may notice more. If there is nothing, say so plainly and do not invent a risk to look useful.
