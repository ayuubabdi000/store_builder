# Trial Guide: The Customer Journey

Use invented people and an invented number. Never pay real money while trying.

## Before

1. Start the database, API, worker, and the program for stores, as in the [README](../../README.md).
2. Have one published store, and your own account as the operator.

## A. Find and decide (Stories 1 to 3), also in a test store

1. Send yourself a product's link in WhatsApp. **Expected**: picture, name, and price before you open it.
2. Search for a word of another product's description. Add a filter. Search for "zzzz". **Expected**: the product, then fewer, then a way on.
3. Give a product three pictures and publish. Enlarge the second one with a finger, and with the keyboard.
4. Set the stock to 2, with 3 in the cart. **Expected**: one press changes it to 2.
5. Set the store to Somali and publish. **Expected**: no English button is left.

## 1. Prepare (Story 5)

1. Open "Payment and delivery". Ask for real orders at once. **Expected**: every missing part is named.
2. Add mobile money, two areas, collecting, and a text about returns. Your password is asked for the payment number.
3. Ask again. As the operator, open "Requests" and say yes. Publish the store. **Expected**: the test notice is gone, and the new one is there.

## 2. Order and pay (Story 4), on a phone

1. Before the cart, find out on a product's page what delivery to your area costs and whether you can return it. Then put two products in the cart and go to checkout. Choose an area. **Expected**: the full sum with delivery.
2. Order. **Expected**: the sum, the number, the name, the order number, and the time limit.
3. Close everything. Open the link again. Enter "TEST 12345". **Expected**: "Payment is being checked".

## 3. Confirm and deliver (Story 6)

1. The Dashboard says that one payment has to be checked. Open the order.
2. Press "I cannot find it", look at the shopper's page, and enter the number again. Then press "I received the money".
3. Mark it as on the way, then as delivered. **Expected**: the shopper's page follows each step.
4. Cancel another paid order. **Expected**: it is under "Money to return" until you note it.

## 4. Follow, cancel, and end (Stories 8 and 7)

1. Change one letter of the link. **Expected**: nothing is there.
2. Order the last piece and cancel it as the shopper. **Expected**: it can be bought again.
3. The test `test_ending.py` moves the time. By hand, set the limit to 6 hours, and look the next day.

## 5. Help and coming back (Stories 9 and 10)

1. Report one product of a delivered order as damaged. Accept it with money back, and finish it. **Expected**: both pages say the same at each step.
2. Refuse another request. **Expected**: a reason is required.
3. Open "My orders", and order the first one again. **Expected**: the cart has today's prices. Then press "Forget my orders on this device".

## 6. Stop

As the operator, stop real orders. **Expected**: within a minute nobody can order, and unpaid orders show no payment details.

## Automatic checks

```powershell
uv run --directory apps/api pytest tests/integration/test_selling.py tests/integration/test_real_orders.py tests/integration/test_order_steps.py tests/integration/test_ending.py tests/integration/test_requests.py tests/integration/test_following.py tests/integration/test_my_orders.py
```
