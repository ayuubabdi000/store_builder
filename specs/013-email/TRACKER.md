# Tracker: Email With Lettr, and Deleting a Store at Once

**Last changed**: 2026-12-31 | **State**: 🙋 46 of 47 tasks are done on 2026-12-31. The last one, T998, is the real try on your server. It needs your domain at Lettr and your yes. Everything is on this computer only.

⬜ not begun | 🔨 in work | ✅ built, server tests green | 🙋 needs you

| Part | State | Tasks | What it means |
|------|-------|-------|---------------|
| Specification, plan | ✅ | | Approved on 2026-12-31 |
| Task list | ✅ | | Approved on 2026-12-31 |
| Setup | ✅ | 3 of 3 | New fields and settings |
| 1. Emails really arrive | ✅ | 9 of 9 | You can connect Lettr. All present emails work. |
| 2. An email for each new order | ✅ | 3 of 3 | No order stays unseen. |
| 3. Delete a store at once | ✅ | 8 of 8 | With a link in an email, beside the 14 days |
| 4. Know what did not arrive | ✅ | 5 of 5 | Wrong addresses are noticed. You are warned at 80 percent. |
| 5. Emails that look like the store | ✅ | 4 of 4 | Logo, colors, receipt, answers to the owner |
| 6. Owners choose what they get | ✅ | 4 of 4 | Stock, the week, and switching off |
| 7. Newsletters | ✅ | 5 of 5 | Built, and locked until you switch them on |
| Final checks | 🙋 | 5 of 6 | With a real try, for which you are asked |

## Waits for Somebody

| What | Who | Needed for |
|------|-----|------------|
| An account at Lettr, and your domain added there | You. You can do it now. | T998 |
| Your yes to real emails | You | T998 |
| Five people, for the words before the last button (SC-1208) | You | |

## Proven or Not

| Question | Answer |
|----------|--------|
| Do emails land in the inbox? | Not known. T998 |
| Does Lettr accept your domain? | Not known. You see it when you add it. |
| Do Lettr's reports look like its documentation says? | Not known. T998 |

## What Was Run on 2026-12-31

- **All server tests**: 3,184 passed and 1 was left out. 2 failed because the computer was too busy: once the test database did not answer, and once a test about time took too long. Both files passed when repeated.
- **Each protection**: 25 were removed once, one at a time, in a copy. Each time a test failed.
- **With the real Lettr**: 5 emails with a test key, one of them handed over twice. Exactly 5 arrived. They were plain text, before the look was built.
- **In a browser here**: deleting a store at once from the choice to the last email, and choosing emails. The new pages were checked at three widths, in light and dark.
- **Not run here**: all other browser tests. GitHub runs them with the pull request.

## Known Limits

- The look of the emails was seen in a browser, and not yet in Gmail, Outlook, or on a phone.
- 100 emails a day are for all stores together. Somebody who places many false orders could use up those that are not kept for safety. Each store then waits until the next day.
- What an email says about "today" counts in universal time, because Lettr counts so.
