# Research: Release 1

## R1. Who refuses

**Decision**: fixed words refuse, and only the clear ones. Everything unclear goes to the operator. The Business Agent may name a rule, which also only asks the operator.

**Why**: principle V, and promise 5 of the specification. A model can be wrong, and an owner must be able to read why.

**Not chosen**: AI alone (nobody can check its reasons), and only a person (every honest owner would wait).

## R2. How words are compared

**Decision**: whole words and short phrases, without capital letters and accents, in English and Somali, with their plural written out. An exception can be written for a phrase, such as "water pistol".

**Why**: parts of words find too much: "drug" is in "drugstore". Every rule can be read and tested.

**Limit**: somebody who wants to hide something will find other words. Reports and the operator's look catch the rest.

## R3. When the check runs

**Decision**: when a brief is submitted, when a product is saved or approved, and again before each publication. After a change of the rules, the worker looks at all stores that are online.

**A forbidden product** is kept from shoppers, and the store stays open. **A forbidden business** in a store that is already online goes to the operator, and is not closed by a program.

## R4. The first list

**Decision**: the list of assumption 1 in the specification is in force from the beginning, marked as "not yet checked by a lawyer" for the operator only.

**Why**: invited people try Store Builder already.

## R5. Where small photos are made

**Decision**: the program that shows stores answers `/images/<id>` itself, and no longer asks the store's own program. Sizes: ***160, 400, and 800*** pixels wide, and the full 1024. Each is made at its first
use and then kept. Without a wish, 800 is sent.

**Why**: every store has asked for `/images/<id>` from the beginning. So stores that are online get smaller photos without being published again (FR-506). The big picture on a product page is shown
with at most 800 pixels.

**Measured before** on 2026-12-28: five photos of 52 to 297 KB, and the first one after 13.4 seconds. Two reasons: the full size, and pictures that are loaded at the same moment.

**Also**: the first photo gets priority, and all others wait until they are about to be seen.

**To try first** (T603): how large 800 pixels really are with these five photos, and whether 5 seconds are possible. If not, the quality goes down before the size does.

## R6. The second step without keeping a secret

**Decision**: the secret for the app is calculated from a new server setting, `ACCOUNT_SECRET`, the account, and a random number that is saved. Without the setting, the choice is not offered.

**Why**: a stolen copy of the database is not enough to make codes. No package for encryption is needed.

**Consequence**: a new value ends every second step. The guide for the server must say so, and the operator can switch it off for each person. It is not the same setting as the one for previews, because that one
may be changed any time.

## R7. Connecting the app

**Decision**: a key of 16 letters in four groups, and a link that opens the app on a phone. No picture to scan.

**Why**: most owners will use one phone for everything, and cannot scan their own screen. A program for drawing the picture would be a new package or 200 lines of our own.

## R8. No way around the second step

**Decision**: setting a new password by email does **not** switch it off, and does not sign in without a code. Switching off, new spare codes, and a new email address need the password and a code.

**Why**: otherwise whoever reads the mailbox would get in.

**Nobody is locked out for good**: 8 spare codes, and then the operator, with a written reason, a record, and a message to the owner.

## R9. Where somebody is signed in

**Decision**: each session remembers the kind of browser and device in plain words, such as "Chrome on Android", when it began, and the day of its last use. No internet address and no place.

**Why**: enough to recognize a foreign device. An address would be one more personal detail to keep.
