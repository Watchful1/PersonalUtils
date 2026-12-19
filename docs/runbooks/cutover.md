# PersonalUtils cutover

Run it from: https://claude.ai/artifact/Jn2ThjEoV7GsuZr5r8MVst

Starts the rewritten PersonalUtils bot in Docker on the new server, checks it
against the old bot, and then stops the old bot's `personal` screen on the
old server.

- **Claude**: the session that wrote this, in the Claude app on your PC. It
  pushes and merges; it never opens a shell on either server.
- **Server**: an SSH session to the new server: `ssh watchful1@15.204.112.194`.
- **PC**: a PowerShell 7 window on your PC (Windows Terminal or `pwsh`), not
  an SSH session. Its commands reach both servers with your SSH key, as
  `ssh` from this PC already does.

Nothing here is irreversible. Stopping the old bot (step 8) loses only what
it holds in memory: its smoothed scores, which rebuild within the hour. Its
files and database stay where they are, and P2 starts it again. Both bots
can run at the same time: they only read from Reddit, and the one cost is a
ban alert arriving twice.

---

## Part 1 — install

- [ ] **1. Hand the merge to Claude.** Claude runs the tests, and stops if
  one fails. Then it merges the `rewrite-for-new-server` branch of
  PersonalUtils into `master` and pushes it to GitHub. The old server never
  pulls, so this changes nothing that runs. Claude asks for nothing.
  **Where:** Claude.
  ```text
  Ready: do step 1 of the PersonalUtils cutover runbook.
  ```
  **Expect:** Claude reports the test result and the commit now on
  `master`. If it reports a problem, stop.

- [ ] **2. Clone the repo on the new server.**
  **Where:** Server.
  ```bash
  cd ~ && { [ -d PersonalUtils ] || git clone https://github.com/Watchful1/PersonalUtils.git; } && cd ~/PersonalUtils && git pull --ff-only && git log -1 --oneline | tee ~/personal-utils-deployed.txt && docker network inspect metrics-write --format 'network {{.Name}} exists'
  ```
  **Expect:** one commit line, the same as Claude's report (also saved in
  `~/personal-utils-deployed.txt`), then `network metrics-write exists`.
  - A different commit: stop and tell Claude both commits.
  - A line ending `network metrics-write not found`: stop and tell Claude.
    The shared services of watchful-infra are not running.

- [ ] **3. Copy the Reddit credentials and the Discord webhook from the old server to the new one.**
  The command reads four values from the `[Watchful1]` section of the old
  server's `~/.config/praw.ini` and writes them to `~/PersonalUtils/.env`
  on the new server, readable by `watchful1` only. It prints the four names
  and never a value. It replaces `.env` only when all four arrive.
  **Where:** PC (a window on your PC, not the SSH session).
  ```powershell
  ssh watchful1@51.81.210.79 "sed -n '/^\[Watchful1\]/,/^\[/p' ~/.config/praw.ini | sed -n -e 's/^client_id *= */REDDIT_CLIENT_ID=/p' -e 's/^client_secret *= */REDDIT_CLIENT_SECRET=/p' -e 's/^refresh_token *= */REDDIT_REFRESH_TOKEN=/p' -e 's/^logging_webhook *= */DISCORD_WEBHOOK_URL=/p'" | ssh watchful1@15.204.112.194 "cd ~/PersonalUtils && umask 077 && tr -d '\r' > .env.new && cut -d= -f1 .env.new && { grep -c = .env.new | grep -qx 4 && mv .env.new .env && ls -l .env | cut -c1-10 || echo 'NOT INSTALLED: .env is unchanged'; }"
  ```
  **Expect:** these five lines:
  ```text
  REDDIT_CLIENT_ID
  REDDIT_CLIENT_SECRET
  REDDIT_REFRESH_TOKEN
  DISCORD_WEBHOOK_URL
  -rw-------
  ```
  - `NOT INSTALLED: .env is unchanged`: stop and tell Claude which names
    were printed. The command is safe to run again.
  - `No such file or directory`: step 2 did not finish. Run step 2 again,
    then this step again.

## Part 2 — check, then start

- [ ] **4. Run the new bot once without sending anything.** It builds the
  image, reads Reddit as u/Watchful1 for one loop, and prints its gauges. It
  sends nothing to Discord and stores no metrics. The first run prints
  nothing for about a minute while the image builds.
  **Where:** Server.
  ```bash
  cd ~/PersonalUtils && make once > ~/personal-utils-once.txt 2>&1; grep -E ' is (ok|shadowbanned|suspended)$|failed|ALERT|^bot_(inbox_size|karma|reddit_scores)|[Ee]rror' ~/personal-utils-once.txt; echo "accounts checked: $(grep -cE ' is (ok|shadowbanned|suspended)$' ~/personal-utils-once.txt)"
  ```
  **Expect:** ten lines like `… INFO u/RemindMeBot is ok`, then two
  `bot_inbox_size` lines, two `bot_karma` lines, some `bot_reddit_scores`
  lines, and last `accounts checked: 10`.
  - A line with `received 401`: the credentials are wrong. Stop and tell
    Claude.
  - A line with `failed` and no `401`: Reddit refused one call. Run the
    step again. If it fails twice, stop and give Claude the command's
    output.
  - `ALERT (not sent): u/… has been shadowbanned` or `suspended`, with that
    account's line ending `is shadowbanned` or `is suspended`: the account
    really is banned. This is the bot working. Continue.
  - `required variable … is missing a value`: run step 3 again, then this
    step.
  - `accounts checked:` under 10 with none of the above: the build failed.
    Stop and give Claude the output of this:
    ```bash
    tail -30 ~/personal-utils-once.txt
    ```

- [ ] **5. Compare the new bot with the old bot.** The command prints the
  new bot's gauges from step 4, then the old bot's gauges now.
  **Where:** PC (a window on your PC, not the SSH session).
  ```powershell
  "--- NEW"; ssh watchful1@15.204.112.194 "grep -E '^bot_(inbox_size|karma|reddit_scores)' ~/personal-utils-once.txt | sort"; "--- OLD"; ssh watchful1@51.81.210.79 "curl -s localhost:8004/metrics | grep -E '^bot_(inbox_size|karma|reddit_scores)' | sort | grep . || echo 'no answer from the old bot'"
  ```
  **Expect:** the two lists show the same lines.
  - `bot_inbox_size`: each number within 5 of the other list's.
  - `bot_karma`: each number within 100 of the other list's.
  - `bot_reddit_scores`: the same ids in both lists. A score can differ by
    a few: the old bot shows an average of its last readings, and the new
    bot has one reading. An id made or expired in the last minutes can be
    in one list only.
  - `no answer from the old bot`: the old bot is not running. Continue;
    there is nothing to compare.
  - A bigger difference, or several ids in one list only: stop and give
    Claude the output.

- [ ] **6. Start the new bot and confirm that its metrics are stored.**
  **Where:** Server.
  ```bash
  cd ~/PersonalUtils && make up && sleep 90 && docker compose logs --tail 40 bot && make -s stored
  ```
  **Expect:** first a table with one container, `personal-utils-bot-1`,
  whose STATUS starts with `Up`. After 90 seconds, the log: the line
  `Starting: 10 accounts to check`, ten `u/… is ok` lines, no line with
  `failed`. Last, `series stored:` with a number of 14 or more (2 inbox, 2
  karma, 10 accounts, and one for each tracked comment and post).
  - `series stored: 0`, or a log line with `Metrics push failed`: wait a
    minute and run the command below. Still 0: do P1 and give Claude what
    P1 prints.
    ```bash
    cd ~/PersonalUtils && make -s stored
    ```
  - A line with `failed`: wait two minutes and run the command below. If
    its newest lines still say `failed`, do P1 and give Claude what P1
    prints.
    ```bash
    cd ~/PersonalUtils && docker compose logs --tail 30 bot
    ```

- [ ] **7. Send a test alert to Discord.** The command sends one message
  through the running bot's webhook. Look for it in the Discord channel
  where the old bot's warnings arrive.
  **Where:** Server.
  ```bash
  cd ~/PersonalUtils && make -s alert-test
  ```
  **Expect:** the output is one line, `Alert: PersonalUtils alert test`. In
  Discord, a message `PersonalUtils alert test` from **PersonalUtils**.
  - No message, or the output has `Could not send the alert to Discord`:
    stop and tell Claude. Leave both bots running and do not do step 8: the
    old bot still sends the alerts.

## Part 3 — stop the old bot

- [ ] **8. Stop the old bot's screen on the old server.** The command saves
  the screen's last output to `~/personal-screen-last.txt` on the old
  server, then ends the `personal` screen and the bot in it. The bot's
  files stay.
  **Where:** PC (a window on your PC, not the SSH session).
  ```powershell
  ssh watchful1@51.81.210.79 "screen -S personal -X hardcopy -h ~/personal-screen-last.txt; screen -S personal -X quit; sleep 3; pgrep -f '[P]ersonalUtils.*main.py Watchful1' > /dev/null && echo 'STILL RUNNING' || echo 'old bot stopped'; screen -ls | grep -c personal"
  ```
  **Expect:** `old bot stopped`, then `0`.
  - `STILL RUNNING`: run the step again. If it says so twice, stop and tell
    Claude. Both bots are running, which is safe.
  - `No screen session found`, then `old bot stopped`: it was already
    stopped. Continue.

- [ ] **9. Hand the finish to Claude.** Claude checks through Grafana that
  the new bot's gauges are fresh. If they are, it merges the
  `personal-utils` branch of watchful-infra into `main`, pushes it, and
  removes that branch's worktree on your PC. The branch changes two
  paragraphs of `docs/DEPLOYMENT.md`, and a push to watchful-infra deploys
  nothing. Claude asks one thing: whether you want a "Personal Utils"
  dashboard in Grafana, and builds it if you say yes.
  **Where:** Claude.
  ```text
  Ready: do step 9 of the PersonalUtils cutover runbook.
  ```
  **Expect:** Claude reports:
  - the age of the newest `bot_karma` sample, under 3 minutes;
  - the commit now on watchful-infra's `main`;
  - the dashboard's link, if you asked for it.

  If Claude reports an age over 3 minutes, the new bot has stopped storing
  metrics. Do P2 so that the old bot covers the ban check, then P1.

## If something goes wrong

P1 stops the new bot and applies after step 6. P2 starts the old bot again
and applies after step 8. After step 8 with a broken new bot, do P2 first,
then P1. To try again after P1, start from step 4; the old bot can stay
running until step 8.

- [ ] **P1. Stop the new bot and keep its logs.**
  **Where:** Server.
  ```bash
  cd ~/PersonalUtils && docker compose logs bot > ~/personal-utils-failed.log 2>&1; docker compose down && docker compose ps -a && tail -50 ~/personal-utils-failed.log
  ```
  **Expect:** a container table with no rows, then the last 50 lines of
  the new bot's log. Give Claude those lines.

- [ ] **P2. Start the old bot again.** The command does nothing if the old
  bot is already running.
  **Where:** PC (a window on your PC, not the SSH session).
  ```powershell
  ssh watchful1@51.81.210.79 "pgrep -f '[P]ersonalUtils.*main.py Watchful1' > /dev/null || { cd ~/PersonalUtils && screen -dmS personal ~/.local/share/virtualenvs/PersonalUtils-wZkMpUky/bin/python src/main.py Watchful1; }; sleep 20; screen -ls | grep personal; curl -s localhost:8004/metrics | grep -c '^bot_karma' || echo 'no answer from the old bot'"
  ```
  **Expect:** a line with `.personal` and `(Detached)`, then `2`.
  - No `.personal` line, or `0` with `no answer from the old bot`: wait a
    minute and run the command below. Not `2`: tell Claude, with the
    output.
    ```powershell
    ssh watchful1@51.81.210.79 "screen -ls; curl -s localhost:8004/metrics | grep -c '^bot_karma'"
    ```

## Claude's side

**Step 1 ("Ready: do step 1"):**
1. In `C:\Users\greg\Desktop\Projects\PersonalUtils`: run the tests
   (`.venv/Scripts/python -m pytest`); stop and report if any fails.
2. `git switch master && git pull --ff-only && git merge --ff-only rewrite-for-new-server && git push origin master`.
3. Report the test count and `git log -1 --oneline`.

**Step 9 ("Ready: do step 9"):**
1. Through the Grafana MCP, query the VictoriaMetrics datasource
   (`PBFA97CFB590B2093`): `time() - timestamp(bot_karma{job="personal-utils"})`
   and `count({job="personal-utils"})`. Report the age. Over 3 minutes: say
   so, tell Greg to do P2 then P1, and stop.
2. In `C:\Users\greg\Desktop\Projects\watchful-infra`: merge branch
   `personal-utils` into `main`, push, remove the worktree
   `.claude/worktrees/personal-utils`. Report the commit.
3. Ask Greg whether he wants the dashboard. If yes, create "Personal Utils"
   in Grafana through the MCP, matching the old one without its folder and
   disk panels: Inbox (`bot_inbox_size`), Karma (`bot_karma`), Comment
   scores and Submission scores (`bot_reddit_scores` by `type`), their vote
   rates (`deriv(bot_reddit_scores{type="…"}[30m])`), and Banned accounts
   (`bot_account_banned`), every query with `job="personal-utils"`. Report
   its link.

The venv path in P2 is the one the old bot ran from on 2026-12-18 (read
from its process list).
