# Trial Guide: Release 1

Use invented people and businesses.

## 1. Forbidden businesses

1. Open "/rules" without signing in. **Expected**: every rule in plain words, and the date.
2. Describe a business that sells handguns, and submit it. **Expected**: nothing is made. You read the rule, and can object.
3. Describe a toy shop with water pistols. **Expected**: everything goes on, and publishing too.
4. Describe a shop for "pistols and more". **Expected**: work goes on, but publishing waits. As the operator, open "To decide" and say yes. **Expected**: it can be published.
5. In a published store, add a forbidden product. **Expected**: shoppers do not see it, the rest works, and the owner reads why.

## 2. Fast photos

1. Open a store that was published before this release. **Expected**: its photos arrive faster, without publishing again.
2. Open a product on a phone. Enlarge the photo. **Expected**: it gets sharper.
3. `PHOTOS=<folder> npm --prefix tests/e2e run test:published -- speed.spec.ts`. **Expected**: the product's first photo within 5 seconds.

## 3. Second step

1. "Your account" → switch it on, and connect an app. Write down the spare codes.
2. Sign out and in. **Expected**: the password alone is not enough.
3. Set a new password by email. **Expected**: the code is still needed.
4. Use a spare code twice. **Expected**: it works once.
5. End another device in the list. **Expected**: it must sign in again.
