# Trial Guide: Credits

Use invented owners, the pretended AI, and `PAYMENT_PROVIDER=pretend`.

1. **Measure.** Type invented provider costs. Let the AI make a store and three pictures. **Expected**: "Earnings" shows both kinds, and the sum is the same as by hand.
2. **Announce.** Switch credits on. **Expected**: the earliest day is 30 days away, and an owner from before reads what changes.
3. **Begin** (in the test database, move that day to now). **Expected**: the owner from before is "ended", the store is still online, and AI buttons lead to the plans.
4. **Nothing without a plan.** Make a new account. **Expected**: writing works. Each AI button and "Publish" lead to the plans, and no AI is asked.
5. **Pay.** Buy "Small". **Expected**: 300 credits within a minute.
6. **Use.** Change a design. **Expected**: the button says 12, then 288 are left, and the list names the store.
7. **Fail.** Let work fail with the pretended AI. **Expected**: the credits are back, and the page says so.
8. **Too few.** With 5 left, change a design. **Expected**: nothing begins. You read that 7 are missing.
9. **Buy more**, by hand and with a coin. **Expected**: they arrive once, and are used after the monthly ones.
10. **The end.** Move the end of the plan to yesterday. **Expected**: AI stops, the store is online, and bought credits wait.
