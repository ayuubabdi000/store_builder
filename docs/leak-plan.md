# If Personal Data Leaks

A leak is when somebody could see, change, or lose data that they should not. **The clock starts when you notice it: 72 hours** until
the Data Protection Authority of Somalia must know, if there is a risk for people (articles 25 to 27).

## The first hour

1. **Write down the time and what you saw.** In Dokploy, in the terminal of `store-builder-api`:

   ```bash
   python -m store_builder.operator.command leak "What happened, in a few words"
   ```

2. **Stop it.** If you do not know how, stop the containers `store-builder-api` and `store-builder-shops`. A closed website harms less than a
   leak. Do not delete anything, because it shows what happened.
3. **See who is affected**: everybody, or the people of one store.

   ```bash
   python -m store_builder.operator.command people all
   ```

   ```bash
   python -m store_builder.operator.command people the-stores-address
   ```

   Keep this list to yourself, and delete it when all is over.

## The first day

4. Change what could be known: the passwords of Hostinger, Dokploy, GitHub, and of each service, and the keys in Dokploy.
5. If the database could be read, end all sessions, and ask everybody to choose a new password:

   ```bash
   python -m store_builder.operator.command sign-everybody-out
   ```

6. Ask Claude to look at the logs with you: what, since when, and through which way?
7. If you know somebody who knows Somalia's data law, call them.

## Within 72 hours

8. Tell the Authority, even if you do not know everything yet. Say:
   - what happened, and when
   - about how many people and records, and of which kind
   - whom they can ask, with your name and address
   - what could happen to the people
   - what you did, and what you will do
9. If the risk is high for somebody, tell them at once, in plain words, and say what they can do themselves, such as changing a password.

## Afterwards

10. Record what happened, whom it touched, and what you did. The Authority may ask for it (article 27).
11. Bring the website back, fix the cause, and write a test for it.

## Practiced

| Date | What | Result |
|------|------|--------|
| 2026-12-27 | Listing the affected people of one store and of all, in an automatic test | Works in under a second. An exercise with you is still open. |
