# Putting the chatbot server online (Google Cloud Run)

Written for someone who does not program. Plan about one hour the first time, half of it waiting.
You need a computer with a browser, a bank card, and your free AI keys.

**[Not tried]** marks a step that nobody has yet done on a real Google account. The screens may look
a little different, and a button may have another name. If something does not match, stop, take a
picture of the screen (never of a key) and ask Claude.

Two rules:

- **Never paste a key into a chat, an email, a file or the black Cloud Shell window.** Keys go in one
  place only: Google's Secret Manager page (part 3).
- Prices below were read on Google's price pages on 31 December 2026, in US dollars, before tax.

## What it costs

| | |
|---|---|
| Nobody uses it | The server sleeps: $0 for the server. Storing it costs up to about $0.35 a month (see "Old images"). |
| Normal use, up to the limit of 400 questions a day | Estimated at $0 to $3 a month. |
| Someone keeps it busy day and night for 30 days | **About $75** for the processor and the memory ($70 with Google's free allowance). |
| Someone attacks it with a flood of requests | **More than that.** Google also charges $0.40 for each million requests and about $0.12 for each GiB sent. 100 requests a second for a whole month would add about $100, and a stronger flood several times that. The server's limits do not prevent this: a refused request is counted by Google too. |

- **The $5 alert only sends an email. It does not stop the spending.** Only you can stop it: see
  "Pause" and "Turn it off". Pause the server the day you get an alert you cannot explain.
- The server is set to one copy at most, which limits the first $75. Google says that it may go over
  this number for a short time, when many requests arrive together. An update can do it too.
- The question limits (50 a day per phone, 200 per internet address, 400 for everyone) are counted in
  the server's memory. **They start again from zero when the server sleeps, restarts or is updated.**
- After a sleep, the first answer takes about half a minute more.
- When 16 people ask in the same second, the last one waits about 7 seconds for the first word. Alone, it is
  under a second, plus the time the AI takes.

How the $75 is calculated: 30 days are 2,592,000 seconds. One processor at $0.000024 a second is
$62.21, and 2 GiB of memory at $0.0000025 per GiB and second is $12.96. The free allowance of each
month (180,000 processor seconds, 360,000 GiB-seconds, 2 million requests) takes off $5.22. Belgium
has Google's lower price ("Tier 1").

## Part 1. Google account and project

1. **[Not tried]** Open <https://console.cloud.google.com> and sign in with your Google account.
   *Result: the Google Cloud page opens and asks you to accept the terms.*
2. **[Not tried]** Click "Start free" (or "Activate") and follow the steps with your country and your
   bank card. *Result: Google says that the account is ready. New accounts usually get a free credit.*
3. **[Not tried]** At the top of the page, open the list of projects, click "New project", name it
   `tijary-chat` and click "Create". *Result: after a few seconds, `tijary-chat` can be chosen in the
   list. Choose it.* Under the name you see the **project ID**, for example `tijary-chat-471203`. Write it down.

**Important for the Gemini key.** Your Gemini key belongs to a Google project too. It stays free only
while *that* project has no bank card (billing) attached. So make the key in another project than
`tijary-chat`, and never turn on billing there. In <https://aistudio.google.com>, the list of keys
shows the project of each key and whether it is on the free tier.

## Part 2. The $5 alert

4. **[Not tried]** Open <https://console.cloud.google.com/billing>, choose your billing account, then
   "Budgets & alerts", then "Create budget".
5. **[Not tried]** Name it `alert`, keep all projects, set the amount to **5** for each month, keep the
   alerts at 50%, 90% and 100%, keep the email box ticked and click "Finish".
   *Result: the budget is in the list. You get an email when $2.50, $4.50 and $5 are reached.*
   The email can arrive some hours late.

## Part 3. The private keys

6. **[Not tried]** Open <https://console.cloud.google.com/security/secret-manager> and check that
   `tijary-chat` is chosen at the top. If Google asks, click "Enable". *Result: an empty list.*
7. **[Not tried]** For each key you have, click "Create secret":
   - Name: exactly one of `GEMINI_API_KEY`, `GROQ_API_KEY`, `OPENROUTER_API_KEY`, `CEREBRAS_API_KEY`,
     `MISTRAL_API_KEY`. Capital letters, no spaces.
   - Secret value: paste the key, without a space or an empty line after it.
   - Leave the rest and click "Create secret".

   *Result: each name is in the list. One key is enough, `GEMINI_API_KEY` and `GROQ_API_KEY` together
   are better.* Up to 6 saved keys are free.

The paid AI providers (Hugging Face, Meta, xAI) are not used by this server, even if you save a key
for them.

## Part 4. Launch

8. **[Not tried]** On the Google Cloud page, click the small `>_` icon at the top right ("Activate Cloud
   Shell"). *Result: a black window opens at the bottom, ready to type.*
9. **[Not tried]** Copy these lines into it, with your own project ID in the first one, and press Enter:

   ```
   gcloud config set project YOUR-PROJECT-ID
   git clone https://github.com/aramharb/tijary-chat-.git tijary-chat
   bash tijary-chat/tool/launch_cloud_run.sh
   ```

   If a box asks for permission, click "Authorize". Leave the page open: it takes 15 to 30 minutes.

   *Result: the last lines are five times `OK`, then `The address of the server: https://...run.app`.*
   Copy this address and give it to Claude: it is not a secret, and the test app needs it.

**If the line about "changing the phone or the address" says `PROBLEM`, pause the server at once (see
"Pause") and tell Claude.** It means that someone could pass the limits. Google does not document how it
gives the caller's address to the server; other users found it by testing, and this check proves it for yours.

If it stops with an error about permissions the first time, wait five minutes and run the last line
again: Google can take a few minutes to apply the rights. Running it again is always safe: it updates the same server.

## Part 5. Check that it works

The launch already checks it. To do it again at any time:

10. **[Not tried]** Open the address with `/api/health` at the end in your browser. *Result: after half a
    minute at most, a line of text with `"status":"ok"` and
    `"embedder":"sentence-transformers/paraphrase-multilingual-mpnet-base-v2"`.*
11. **[Not tried]** In Cloud Shell: `python3 tijary-chat/tool/check_online.py https://YOUR-ADDRESS`.
    *Result: five lines that start with `OK`.* It asks one real question, which counts in the limits.
    If the line about "changing the phone or the address" says `PROBLEM`, pause the server. `LATER` is not a
    fault: the check could not be made now, often because a limit was already reached. Run it again in two
    minutes or the next day.
12. **[Not tried]** Later, with the test app: ask a question on Wi-Fi with one phone and on mobile data with
    another. *Result: both get an answer.*
    Then run step 11 again and, within the same minute, open the address with `/api/articles/1` at the end on
    a phone that uses mobile data, not your Wi-Fi. *Result: the text of an article.* If it shows
    `rate_limited`, Google counts all users as one: pause the server (see "Pause") and tell Claude.

## Update it

A change of the code never goes online by itself.

13. **[Not tried]** In Cloud Shell:

    ```
    git -C tijary-chat pull
    bash tijary-chat/tool/launch_cloud_run.sh
    ```

    *Result: the same `OK` lines, and the same address.* The old version answers until the new one is ready.

**Change a key.** **[Not tried]** In Secret Manager, click the name of the key, "New version", paste the
new key, tick "Disable all past versions" and confirm. Then run the launch line again. *Result: the same `OK`
lines.*

**Change a limit.** **[Not tried]** Open <https://console.cloud.google.com/run>, click `tijary-chat`, "Edit &
deploy new revision", "Variables & Secrets", "Add variable", for example `RATE_ALL_PER_DAY` with the
value `200`, then "Deploy". *Result: a green tick after a minute or two.* The names are in
the README, under "Usage limits". Do not change the memory, the processor or the number of copies: they set
the price.

## Read the cost

14. **[Not tried]** Open <https://console.cloud.google.com/billing>, then "Reports", and choose "Current
    month" and "Group by: Service". *Result: one line for each Google service. Cloud Run is the server, Artifact
    Registry is the storage of the image.* The numbers can be a day late. Look once a week at first.

## Old images

Each launch stores a copy of the server, an "image", of 1 to 2 GiB. The first half GiB is free, then it
is $0.10 for each GiB and month. The launch asks Google to keep only the 2 latest ones: at most about $0.35 a month.

15. **[Not tried]** To check, open <https://console.cloud.google.com/artifacts>, click
    `cloud-run-source-deploy`, then `tijary-chat`. *Result: 2 versions, or 3 for a day after a launch.* To remove
    older ones by hand, tick them and click "Delete". Never delete the latest one: the server could not wake up.

## Pause

16. **[Not tried]** Open <https://console.cloud.google.com/run>, click `tijary-chat`, then "Security",
    choose "Require authentication" and click "Save". *Result: within a minute or two, the `/api/health`
    address says "Forbidden" and the app cannot reach the server.* Google does not charge for the requests it
    refuses this way. Choose "Allow public access" to open it again.

## Turn it off and delete everything

17. **[Not tried]** The server only: on <https://console.cloud.google.com/run>, tick `tijary-chat`, click
    "Delete" and confirm. *Result: the list is empty and the address no longer works.* The stored images still cost
    a few cents (step 15). Part 4 puts it back.
18. **[Not tried]** Everything, for good: open <https://console.cloud.google.com/cloud-resource-manager>, tick the
    project `tijary-chat`, click "Delete" and type its ID. *Result: Google says that the project is shut
    down. The server, the images and the saved keys go with it, and nothing more is charged.* Usage from before
    can still appear on the bill for a day or two.
19. **[Not tried]** To remove the card too: <https://console.cloud.google.com/billing>, your account,
    "Account management", "Close billing account". *Result: the account is shown as closed.*

If you think that a key was seen by someone, delete it on the site of the AI provider: deleting it at Google
is not enough.

## What Google and the server write down

The server writes neither the questions nor the internet addresses of the callers. Google makes its own list
of requests by itself.

20. **[Not tried] To check at launch:** on the Cloud Run page, click `tijary-chat`, then "Logs", and open one
    request. Look whether it shows the internet address of the caller (`remoteIp`), and how long Google keeps
    this list (probably 30 days). *Result: tell Claude what you see.* The privacy note of the app must say it before
    other people use the app.
