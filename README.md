# Help desk triage

Sorts incoming IT support requests so the most urgent one is always at the top of the queue.

You paste in what the user wrote. The tool decides the type of problem, sets a priority, works out the reply deadline in working hours, suggests the first troubleshooting steps and drafts a first reply. It also spots when two people report the same problem.

![The ticket queue](docs/queue.png)

## Why I built it

On a small help desk, the first minutes of every ticket go on the same questions: what is it, how bad is it, who answers first? I did first-line support for a company of about 30 people and wanted those answers to be instant and consistent.

## What it does

- **Type:** access, hardware, network, software, email, printer or security.
- **Priority P1 to P4:** based on how many people are affected, whether work is blocked, and urgency. Security tickets always start at P1.
- **Deadline:** counted in working hours (Monday to Friday, 09:00 to 17:30). A four-hour ticket logged at 17:00 on Friday is due at 12:30 on Monday.
- **Duplicates:** a second report of an open problem is linked to the first.
- **Unsure? It says so.** Low-confidence guesses are marked for a person to check.
- **Web queue and API:** a small web page for the desk, and a JSON API for forms, chatbots or n8n.

![One ticket](docs/ticket.png)

## How the sorting works

Two parts work together:

1. A naive Bayes text classifier, written from scratch in `triage/classifier.py`, trained on the sample tickets in `data/tickets.csv`.
2. Keyword clues in `triage/engine.py` that add weight to a category. Security clues count double, because a missed security ticket costs more than a false alarm.

Tested with 5-fold cross validation on 164 sample tickets:

| Method | Correct on unseen tickets |
|---|---|
| Model alone | 55.5% |
| Keywords and model together | 89.6% |

The sample is small and I wrote the tickets myself, and the keywords were tuned on the same data, so real accuracy will be lower. Run `python -m triage.evaluate` to repeat the test.

## Run it

```bash
pip install -r requirements.txt
python app.py            # then open http://127.0.0.1:5000
```

From the command line:

```bash
python -m triage "The whole office has lost internet and nobody can work"
```

From another system:

```bash
curl -X POST http://127.0.0.1:5000/api/triage \
  -H "Content-Type: application/json" \
  -d '{"text": "I clicked a link in an email and typed my password", "requester": "Sam Taylor"}'
```

Set `TRIAGE_VIPS="name one,name two"` to raise tickets from named people by one level.

## Tests

```bash
python -m pytest
```

22 tests cover the categories, priorities, working-hours deadlines, duplicates and the web app.

## Limits

- English only.
- No login. Run it on an internal network, not the public internet.
- The built-in web server is for trying it out. Use a proper server such as gunicorn for real use.

## Licence

MIT
