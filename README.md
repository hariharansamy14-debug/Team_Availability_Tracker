# Team Availability Tracker

A dashboard showing who on the team is available. Flask, SQLite and plain HTML, CSS and JavaScript.

## Deployed Link
https://earnest-pasca-fcbca4.netlify.app

## Setup and run
Needs Python 3.9 or newer.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python app.py
```
Open http://127.0.0.1:5000. The database `team.db` is created with 6 sample members on first run. Delete it to reset.

## Features
Add your own details, edit or remove a member, add a status note, search by name or role, and filter by availability. The count at the top always covers the whole team. There is no login, so anyone with access can edit any member.

## API
| Method | Path | Body | Result |
|---|---|---|---|
| GET | `/members` | none | list of `{id, name, role, available, email, phone, note}` |
| POST | `/members` | `name`, `role` required | new member; 400 for bad input |
| DELETE | `/members/<id>` | none | 204, or 404 |
| PATCH | `/members/<id>` | any member fields | updated member; 400 for bad input, 404 for unknown id |

## How wrong states are avoided
- A card changes colour only after the server confirms. The toggle is locked while saving.
- On failure the toggle switches back, an error appears, and the page re-reads the server in case the change was saved but the reply was lost.
- If the server is unreachable, the page says the states may be out of date and retries.
- Cards and the count are drawn from the same data.

The page does not live-update when someone else makes a change; refresh to see it.

## Test
```bash
python -m unittest discover tests
```
To see the error handling, start the app with every change failing:
```bash
FAIL_PATCH=1 python app.py                    # macOS / Linux
$env:FAIL_PATCH="1"; python app.py            # Windows PowerShell
```

## Screenshots
### Desktop
![Desktop view](screenshots/desktop.png)

### Phone
<img src="screenshots/phone.png" alt="Phone view" width="360">
