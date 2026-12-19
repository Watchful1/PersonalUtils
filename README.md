# PersonalUtils

Watches Greg's Reddit accounts. Once a minute, as u/Watchful1, it:

- checks the accounts in [accounts.txt](accounts.txt) for a shadowban or
  suspension (each account hourly) and tells Discord when one is banned,
  once a day while it stays banned, and when it comes back;
- counts the unread inbox (`bot_inbox_size`, by `type`: messages, comments);
- reads the karma totals (`bot_karma`, by `type`: comment, submission);
- tracks the scores of comments from the last 2 days and posts from the last
  5 (`bot_reddit_scores`, by `id` and `type`), smoothed over recent readings
  because Reddit fuzzes them.

`bot_account_banned` (by `username`) is 1 while an account is banned. If
every loop fails for 30 minutes, Discord hears that too, and again when it
recovers. A single failed Reddit call is only logged.

It keeps nothing on disk. After a restart the smoothed scores start again,
and an account that is still banned alerts again.

## Running

It runs in Docker on the box (`15.204.112.194`, `~/PersonalUtils`), beside
watchful-infra's shared services:

- **Metrics**: pushed each loop to VictoriaMetrics over the `metrics-write`
  network, under `job="personal-utils"`.
- **Logs**: stdout, collected into the `logs-box` store:
  `_stream:{project="personal-utils"}`.
- **Secrets**: `.env` beside the compose file ([.env.example](.env.example)).

On the box: `make deploy` (pull, rebuild, restart), `make logs`, `make once`
(one loop that prints the gauges and alerts and sends nothing). The first
start was [docs/runbooks/cutover.md](docs/runbooks/cutover.md).

To change the accounts, edit `accounts.txt`, push, and `make deploy`.

## Developing

Python 3.15, PRAW 8.

```
uv venv --python 3.15 .venv
uv pip install --python .venv -r requirements-dev.txt
.venv/Scripts/python -m pytest
```

The tests use a fake Reddit; none needs credentials.
