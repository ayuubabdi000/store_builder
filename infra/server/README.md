# Put Store Builder on Your Server

For a server with [Dokploy](https://dokploy.com), Ubuntu or Debian, 4 cores, and 16 GB of memory. Do the steps in order.
**Never send a password, token, or settings file in chat or email.**

What you get:

| Address | What it is |
|---------|------------|
| `https://store.garaadcommerce.tech` | The workspace, where you make stores |
| `https://api.store.garaadcommerce.tech` | Lets the search service fetch a photo that you search with |
| `https://….preview.store.garaadcommerce.tech` | Private previews, one address for each store version |
| `https://….shops.garaadcommerce.tech` | Published stores, which everybody can open. At most six at once. |

## 1. Point the domain to the server

In Hostinger, open **Domains**, choose `garaadcommerce.tech`, and open **DNS / Nameservers**. Add these four entries, with
your server's address (Hostinger shows it on the VPS page) as the value.

| Type | Name | Value |
|------|------|-------|
| A | `store` | your server's address |
| A | `api.store` | your server's address |
| A | `*.preview.store` | your server's address |
| A | `*.shops` | your server's address |

**Do not change any other entry.** Snapshop uses `snapshop.garaadcommerce.tech` and `api.garaadcommerce.tech` on the same
domain. It can take from a few minutes to a few hours until the new entries work.

## 2. Install the stronger wall for building stores

Stores are built from code, so they run behind [gVisor](https://gvisor.dev), which keeps them away from the server's own
system. In Hostinger, open the VPS and its **Browser terminal**, and run these one after another.

```bash
apt-get update && apt-get install -y ca-certificates curl gnupg
```

```bash
curl -fsSL https://gvisor.dev/archive.key | gpg --dearmor -o /usr/share/keyrings/gvisor-archive-keyring.gpg
```

```bash
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/gvisor-archive-keyring.gpg] https://storage.googleapis.com/gvisor/releases release main" > /etc/apt/sources.list.d/gvisor.list
```

```bash
apt-get update && apt-get install -y runsc && runsc install && systemctl reload docker
```

Check it. The answer must contain "Hello from Docker!":

```bash
docker run --rm --runtime=runsc hello-world
```

If it says that the runtime is unknown, run `systemctl restart docker` and check again. That restarts everything on the
server, including Dokploy, for about a minute.

## 3. Make the settings on your own computer

In the project folder, with your own email. Only that email will be able to create an account.

```powershell
python infra/server/make_settings.py store.garaadcommerce.tech you@example.com
```

Open the file it made, and change the line `SHOPS_DOMAIN` to `SHOPS_DOMAIN=shops.garaadcommerce.tech`.

The script writes `.env.server` with new random passwords and your AI and marketplace keys. Git ignores it. If the script names
something to fill in, open the file and fill it in.

## 4. Create it in Dokploy

1. In Dokploy, open **Git** and connect your **GitHub** account. Give it access to the `store_builder` repository only.
2. Create a **Project** named `store-builder`, and in it a **Compose** service. Choose the type **Docker Compose**.
3. As the provider, choose **GitHub**, the `store_builder` repository, and the branch `main`.
4. Set **Compose Path** to `./infra/server/compose.yaml`.
5. Open the **Environment** tab, paste everything from `.env.server`, and save.
6. Leave the **Domains** tab empty. The addresses are already in the file.
7. Turn **Auto Deploy** off, so that nothing changes on the server until you say so.
8. Press **Deploy**. The first time takes about 10 minutes.

Then put the contents of `.env.server` in your password manager, and delete the file from your computer. Without
those passwords, a backup cannot be restored on a new server.

## 5. Check it

Open `https://api.store.garaadcommerce.tech/health`. It must say `{"status":"ok"}`. Then open `https://store.garaadcommerce.tech` and
create your account.

In Dokploy, open the terminal of the container `store-builder-worker` and run:

```bash
python -m store_builder.sandbox.selftest
```

It must end with "This server can build stores safely." If it does not, do not use the server yet.

In the terminal of the container `store-builder-backup`, make the first backup:

```bash
backup.sh now
```

It must say "BACKUP OK".

## 6. Publish a store

Create a store in the workspace, look at its preview, and press **Publish**. It takes about a minute, and then the page
shows the store's address.

If your server was installed before stores could be published on it, do this first:

1. Add the entry `*.shops` from step 1.
2. In Dokploy, in **Environment**, set these two lines, and remove every line that starts with `VERCEL_`:

   ```text
   DEPLOYMENT_PROVIDER=server
   SHOPS_DOMAIN=shops.garaadcommerce.tech
   ```

3. Save, press **Deploy**, and run the self-test from step 5 again.

## Later

- **New version**: press **Deploy** again in Dokploy. The database is updated by itself, and nothing is lost. To try each version on a copy
  first, and to be able to go back, do [New versions](#new-versions-the-test-copy-and-going-back) once.
- **Text model from an online service**: for a service that uses OpenAI's request format, set these lines in
  **Environment**, save, and press **Deploy**. `IMAGE_MODEL_PROVIDER=off` leaves pictures out.

  ```text
  CODING_MODEL_PROVIDER=compatible
  CODING_MODEL_URL=<the address, which usually ends with /v1>
  CODING_MODEL_TOKEN=<your key>
  CODING_MODEL_NAME=<the name of the model>
  CODING_MODEL_PER_MINUTE=<requests a minute that your plan allows>
  CODING_MODEL_AT_ONCE=<requests at the same time, 1 if you do not know>
  IMAGE_MODEL_PROVIDER=off
  ```

  With more than 2 at the same time, set `WORKER_CONCURRENCY` to the same number. Each one needs more memory. If your service has trouble
  with the form of answers, set `CODING_MODEL_FORMAT=off`.

  For **DeepInfra**, the chosen service, make the key at `https://deepinfra.com/dash/keys`, and set a spending limit there. Not tried yet:

  ```text
  CODING_MODEL_PROVIDER=compatible
  CODING_MODEL_URL=https://api.deepinfra.com/v1/openai
  CODING_MODEL_TOKEN=<your key>
  CODING_MODEL_NAME=deepseek-ai/DeepSeek-V4.1-Flash
  CODING_MODEL_PER_MINUTE=0
  CODING_MODEL_AT_ONCE=2
  ```

- **Pictures from Cloudflare**: set these lines, save, and press **Deploy**. Remove any other `IMAGE_MODEL_` line. In
  Cloudflare, open **Workers AI**, then **Use REST API**, to make the token and copy the account ID. Stay on the
  **Workers Free** plan: it stops at its daily amount, and the paid plan charges for more.

  ```text
  IMAGE_MODEL_PROVIDER=cloudflare
  IMAGE_MODEL_ACCOUNT=<your account ID>
  IMAGE_MODEL_TOKEN=<your Workers AI token>
  ```

- **Names from owners' photos**: owners who sell already can let an AI suggest names, texts, and categories for their photos. It is off
  until you add this line, save, and press **Deploy**. It uses the account and the token of "Pictures from Cloudflare" above, so set those
  lines first. Pictures and names share the daily amount of the free plan: a photo needs about 36 of 10,000 neurons, so at most about 280
  photos a day for all stores together. After that, owners type the names themselves. Each owner is asked before the first photo is sent.
  Before you switch it on, the privacy page must name it (`docs/personal-data.md`).

  ```text
  SEEING_MODEL_PROVIDER=cloudflare
  ```

- **Pictures from Kaggle**: each new session has another address. Put the new `IMAGE_MODEL_URL` in **Environment**, save, and press
  **Deploy**. Its text model is refused on a real server, because its license forbids any business.
- **Credits**: a product search on the server uses real API.SH credits.
- **More people**: in the terminal of the container `store-builder-api`, make a personal invitation. It works once, for 7 days, and only
  for that address. Send the link to the person yourself.

  ```bash
  python -m store_builder.operator.command invite somebody@example.com
  ```

- **Somebody forgot their password, or cannot confirm their address**, and there is no email service yet: make sure who it is, for example by
  calling them. Then make a link in the same terminal, and send it to them. Whoever has the link can use it.

  ```bash
  python -m store_builder.operator.command link somebody@example.com password
  ```

  ```bash
  python -m store_builder.operator.command link somebody@example.com confirm
  ```

  For a wrong address: `python -m store_builder.operator.command address old@example.com new@example.com`

- **Emails with Lettr**: do this once. The free plan allows 100 emails a day for all stores together.

  1. Make an account at `https://app.lettr.com/register`.
  2. Under **Domains**, add `store.garaadcommerce.tech` as a sending domain. Lettr shows entries for DKIM, CNAME, and DMARC. In Hostinger, open
     **Domains**, then **DNS / Nameservers**, and add each one exactly as it is shown. Go back to Lettr and press **Verify**. It can take some hours.
     Lettr also judges the address. If it is not accepted, write to `support@lettr.com`.
  3. Under **API Keys**, create a key of the type **Live** with the permission **Sending Only**, and allow only this domain. Copy it. It is shown once,
     and it can write to people in your name, so never put it into a chat or the project.
  4. In Dokploy, in **Environment**, add these lines. Save, and press **Deploy**.

     ```text
     MAIL_PROVIDER=lettr
     LETTR_KEY=<your key>
     MAIL_FROM=Store Builder <hello@store.garaadcommerce.tech>
     ```

  5. Ask for a new password for your own account. The email must come within a minute. If it does not, `/status` and your overview say what is wrong.

  6. So that you and owners see what did not arrive: make a password in your password manager, with at least 32 letters and numbers. Add it in Dokploy as
     `MAIL_REPORTS_PASSWORD=`, save, and press **Deploy**. Then, in Lettr under **Webhooks**, create one with the address
     `https://api.store.garaadcommerce.tech/hooks/lettr`, the events **delivery**, **bounce**, **spam complaint**, **list unsubscribe**, and
     **link unsubscribe**, and the authentication **Basic** with the user name `lettr` and that password. Lettr tries the address when you save.
     Your overview then shows the numbers under **Emails**.

  With a paid plan, also set `MAIL_PER_DAY=0`, and `MAIL_PER_MONTH` to what the plan allows. If the day is used up, emails wait for the next one. 20 of
  100 are kept for signing in and safety. While the key or the domain is refused, all emails wait, for at most 3 days.
  Before others get emails, the privacy page must name Lettr (`docs/personal-data.md`).

- **Newsletters of stores** are locked. To open them, set `NEWSLETTERS=on`, save, press **Deploy**,
  and allow each store by itself in your overview, under **Emails**. A store with too many complaints stops by itself.

- **Emails with another service**: set these lines with what the service shows you, save, and press **Deploy**. Here, an email whose sending broke off is
  not sent again, because it could arrive twice.

  ```text
  MAIL_PROVIDER=smtp
  MAIL_HOST=<the service's address>
  MAIL_PORT=587
  MAIL_USER=<your user name there>
  MAIL_PASSWORD=<your key there>
  MAIL_FROM=Store Builder <hello@your-domain>
  ```

- **Your name and address**: set `OPERATOR_NAME`, `OPERATOR_COUNTRY`, and `OPERATOR_EMAIL`. The page "Contact" then shows them to everybody.
- **Legal texts**: they are drafts in `apps/workspace/src/texts/legal/index.ts`. When you have approved them and no gap in brackets is left, set
  `TERMS_VERSION` to the version at the top of that file, save, and press **Deploy**. From then on everybody can read them, and each owner is
  asked once to agree. If the version does not match, the pages stay hidden, but owners would be asked all the same, so copy it exactly.
- **Your overview**: all accounts, stores, limits, reports, blocking, invitations, and links, at `https://store.garaadcommerce.tech/operator`. For
  everybody else this page does not exist. Set it up once:

  1. In the terminal of `store-builder-api`, make a secret:

     ```bash
     python -m store_builder.operator.command secret
     ```

  2. Install an authenticator app on your phone, such as Google Authenticator or Aegis. Choose "enter a setup key", type any name, and type the
     letters after `OPERATOR_SECRET=`. The kind is "time based".
  3. In Dokploy, in **Environment**, add the line that you got, and `OPERATOR_ACCOUNT=` with the email address of your own account. Save, and press
     **Deploy**.
  4. Put the secret into your password manager too. It is the way back in when the phone is lost.
  5. Sign in, open the address above, and type the code from the app.

  Whoever has the secret and your password can see all accounts, so never send it to anybody. Your own account has no limits.
- **Who may join**: only people that you invite. "Settings" in your overview has a switch for everybody. It needs an email service, and first every
  point of "Before open sign-up" in `docs/acceptance.md`. If more than 200 people sign up within an hour, it closes itself and sends an alarm.
- **Reports about stores**: look at "Reports" in your overview once a day.
- **Real orders**: owners can prepare payment and delivery, and ask you under "Requests". You can only say yes once the terms are in force and
  `REAL_ORDERS=on` is set. **Leave it off** until everything under "What must be true
  first" in `specs/005-customer-journey/spec.md` is done. The private page of each order depends on `PREVIEW_SIGNING_SECRET`: with a new value, every link
  that shoppers saved stops working. Owners find the new ones on the page of each order.
- **Somali**: sign-in, sign-up, the account page, and emails exist in Somali too. To show them, set
  `LANGUAGES=en,so`, save, and press **Deploy**.
- **Backups**: made every night at 02:30 UTC, tested by restoring them into a separate database, and deleted after 14 days. They
  are on the same server, so they do not help if the whole server is lost. Turn on Hostinger's own VPS backups too, or
  use Dokploy's **Volume Backups** to send the `backups` volume somewhere else.
- **Web addresses of owners** (such as `honeywick.com`) are built and **switched off**. They need two settings: `OWN_ADDRESSES=on` and
  `OWN_ADDRESSES_RULE=^.+$`. The second one lets the web server pass on every address that nobody else wants. **Not tried on a real server yet.**
  The risk: the web server could also take the address of Dokploy itself, and then nothing opens. So try it only like this:
  1. Make a backup, and keep a second window open that is signed in to the server with SSH.
  2. In Dokploy, in **Environment**, add both settings, save, and press **Deploy**.
  3. Within a minute, open the Dokploy page, your workspace, and one published store in a **private window**. All three must open.
  4. If one of them does not: remove both settings and press **Deploy** again. If Dokploy itself does not open, use the second window:
     `docker stop $(docker ps -q --filter name=store-builder-tls)` gives Dokploy its address back at once. Then remove the settings.
  5. If all three open: connect a real address in a store, under "Publish".
- **Certificates**: the preview of each store and each published store gets its own free certificate, at most 50 a week
  together. New versions need no new one. If that is ever not enough, one certificate for all can replace them.
- **Visitors' addresses**: the web server names each visitor of a store to the program with the certificates (PROXY protocol), so that
  limits count people and not the server. If that ever stops working, only the limits for the whole store are left.
- **After a restart**: published stores open again by themselves, within a few minutes.

  **A second step for owners.** They can protect their accounts with a code from an app too. It is offered as soon as the setting
  `ACCOUNT_SECRET` has a value of at least 32 characters. This makes one:

     ```bash
     python -c "import secrets; print(secrets.token_hex(32))"
     ```

  Put it into your password manager, and **never change it**: a new value ends the second step of everybody, and nobody of them can sign in
  until you remove it on the page of their account. For your own account, there is a command:
  `python -m store_builder.operator.command second-step-off you@example.com "New secret"`.

### What AI work costs you

Open "Earnings" in your overview, and type what your providers charge. It counts from now, and work from before gets its cost then. After
two weeks, compare a month with the bills of your providers. Nobody but you sees this page.

### Searches, and looks at suppliers' prices

Once a week, the supplier's price of each approved product is looked at again, in stores that are online and whose owner's plan runs. Your own
stores need no plan. Owners pay nothing for it. You do: each look costs one credit at API.SH, as a search does.

- **What it costs**: 1,000 credits a month are free there, and searches use them too. After that it is $2 for 1,000, as of 2026-12-29. A store
  with 20 products needs about 87 looks a month, which is 17 cents.
- **The limit**: open "Earnings" in your overview, "Searches and looks at suppliers". It allows **500 looks a month** until you type another
  number, so at most $1. With about 100 stores you would need 8,700. If the month is used up, products are looked at later, and searches of owners
  go on.
- **Switching the looks off**: type 0 there. It counts at once, and needs no **Deploy**.
- **"The product search keeps failing"** in your overview: look at your account at API.SH. If your credits there are used up, the looks rest for a
  day and then try again. Searches do not work until you have new ones.
- **Exchange rates** are read once a day, without a key and without a cost. If that fails, the old ones stay, and the pages show their day. In the log
  of `store-builder-worker` you then find "exchange rates stay as they are" with the reason.
- **Their conditions**: keep the link "Rates By Exchange Rate API" on the pages. It is what they ask for.

### Payments with ChainPayments

Owners can pay for their plan with USDC or USDT, and it begins by itself. It is **off**, and **not tried with a real key yet**. Leave it off until
your accountant has answered, and every step below is done. Paying by hand always stays.

1. Make an account at ChainPayments, and add **your own** wallet for each coin that you offer. Whoever loses its secret words loses the money.
   Never type these words into any website, and never send them to anybody.
2. In their **API Keys**, make a key only for this website. It begins with `crypt_`.
3. In their **Settings**, **Webhooks**, add `https://api.store.garaadcommerce.tech/hooks/chainpayments`, and set a signing secret of at least 32 characters.
   **Without a signing secret, their messages have no signature, and all of them are refused.**
4. In Dokploy, in **Environment**, add these lines yourself, save, and press **Deploy**:

   ```text
   PAYMENT_PROVIDER=chainpayments
   CHAINPAYMENTS_ENVIRONMENT=live
   CHAINPAYMENTS_API_KEY=<your key>
   CHAINPAYMENTS_WEBHOOK_SECRET=<your signing secret>
   CHAINPAYMENTS_COINS=tron/usdt,polygon/usdc
   ```

5. In their settings, press **Send test**. It must say that it worked. If it says 401, the two secrets are not the same.
6. Make one small real payment, as step 3 of `specs/007-chainpayments/quickstart.md` says, before any owner uses it.

- **Unclear payments** (too late, too little, or not as agreed) wait for you in your overview, under "Plans". Look into your wallet first.
- **"The payment service refuses us"** in your overview: look at your account there. Is a bill late, a wallet missing, or the key ended?
- **Switching it off**: set `PAYMENT_PROVIDER=off`, and press **Deploy**. Payments that are open then are not watched any more, so look at them first.
- **A new key or signing secret**: change it there and here, one right after the other. Payments are found also without messages, a few minutes later.
- **Money back**: send it from your own wallet. Neither ChainPayments nor Store Builder does that.

### More servers for more stores

One server has room for six stores that are online. More servers are **off**, and **not tried with a real server or a real purchase yet**.
Other servers only show stores. The database, all keys, and the backups stay on this one, so **losing this one still loses everything
that has no backup elsewhere**.

All settings, in Dokploy under **Environment**. Type them yourself:

| Setting | What it is | Who gets it |
|---------|------------|-------------|
| `HOSTING_SECRET` | At least 32 characters. Every other server gets a secret of its own that is made from it. | API, worker, and the program that shows stores |
| `HOSTING_ADDRESS` | The IP address of **this** server. Other servers answer only this one. | API and worker |
| `HOSTING_VERSION` | The number of the finished programs for new servers. Not needed if `VERSION` is set. | API and worker |
| `HOSTING_PROVIDER` | `off`, or `hostinger`. Only needed for buying. | The same as the secret |
| `HOSTINGER_TOKEN` | Your key at Hostinger. **It can spend your money.** Only needed for buying. | **Only the worker** |

**A server that you buy yourself** (try this first)

1. Do "Once, on GitHub" in the next section, because other servers get finished programs.
2. Make the secret, put it into your password manager, and set the first three lines of the table. Save, and press **Deploy**.

   ```bash
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```

3. Buy an **empty** VPS with Ubuntu or Debian and at least 4 GB of memory. 8 GB has room for six stores.
4. In your overview, open **Servers**, **Add a server that you bought**, and type its name, address, and memory. You get a script with a secret.
   **Never send it to anybody.**
5. Open the terminal of the **new** server as root, paste the whole script, and press Enter. Wait for "Done". It closes every other way in, also SSH.
   Never do this on this server.
6. Within some minutes the page says "in use". Before that, an invented store was tested there.

**Buying by itself**

Do this only after the part above has worked, and **do the first purchase together with whoever builds Store Builder**. Until then the program refuses to buy
anything real, whatever is set here.

1. In your overview, under **Servers**, decide every limit: the share of plan payments, the tax, the most for one server and for one month, which
   servers are allowed, and how many stores fit on one. Nothing is decided for you, and without all of them nothing is bought.
2. In Hostinger, look at your payment method, and turn on messages about payments. Hostinger charges it directly. **The money in Store Builder is only a
   note**, so your payment method must really have it.
3. In Hostinger, make an API token with an end date. Set `HOSTING_PROVIDER=hostinger` and `HOSTINGER_TOKEN`, save, and press **Deploy**.
4. Under **Servers**, press **Switch it on**. From then on, a server is bought only if owners who have paid find no place, and the money for three months is there.

- **Renewals**: a server that you bought yourself is yours to renew. For one that Store Builder bought, it switches off Hostinger's own renewal, and renews it 7 days before the end, with money that is there. If
  something is missing, you get an alarm 10 days before the end. **While buying is switched off, nothing is renewed either.** Then renew them at Hostinger yourself.
- **"Not clear, needs you"**: an answer of Hostinger was lost. Look into your account there first, and then say on the page what you found. Never order again before that.
- **A server is lost**: after 5 minutes you get an alarm, and after 15 its stores move to free places. If there are none, they wait, and their owners read it.
- **Switching it off at once**: under **Servers**, press **Switch it off now**. An order that was sent already is still looked after. If the key may be known to somebody,
  also delete the token in Hostinger.
- **A new secret between servers**: set `HOSTING_SECRET` to the new one, a comma, and the old one. Deploy, make the script of each server again, and run it there. Then
  remove the comma and the old one.

### Many visitors, reserved power, and a server for one store

**Switched off, and not tried on a real server yet.** Without the setting, everything is as before: a store that gets more than 3,000
requests in a minute says that it is very busy.

**Switch it on** (try it on the test copy first)

1. In Dokploy, under **Environment**, add `TRAFFIC=on`. Save, and press **Deploy**. Only the program that shows stores gets it.
2. Open a store, change a price, and look again after 10 seconds. Close the store, and look again after 5 seconds.
3. To switch it off, write `TRAFFIC=off` and press **Deploy**. Nothing is lost.

With it, a finished page is kept for 10 seconds and shown to everybody, a store has no limit for visitors any more, and a store takes up
to 600 orders in a minute, before 30. Somebody who opens hundreds of pages in a minute is still stopped.

**The traffic test on a server** (before you decide how much reserved power is)

It refuses your real website. So it needs the test copy, or another server like yours with invented stores.

1. Start the copy at a quiet time, with `TRAFFIC=on` and two invented stores that are online. The copy has one place, so set `MOST_SHOPS`
   to 2 in its compose file for this day. It uses the same processor as your real stores, so they get slower during the test.
2. On **another** computer, in the project folder:

   ```powershell
   uv run --directory apps/api python ../../tests/load/run.py https://first-store.shops.copy.example.com --neighbor https://second-store.shops.copy.example.com
   ```

3. It opens more and more pages until they get slow, and says how many a minute went well. Write it into `docs/measurements.md`.

**Decide how much reserved power is**

Under **Servers**, **Power of stores**, choose how many copies of itself such a store runs: 2 to 8. Each copy takes one place. With 6 places and 3
copies, one reserved store leaves room for three others. Then write under **Plans** how many stores of a plan have reserved power. Before you
have chosen the number, nobody can buy it.

**Give a server to one store**

1. Somebody asks, and you get an email. Under **Servers**, name a price for all months. It has to cover the server. Nobody is held to it until they pay.
2. The owner pays you and types the number of the payment. Look into your own account, and say "Yes, it has arrived" only if it has.
3. **Only now** buy the server, and add it as in the part above.
4. When it says "in use" and is empty, press **Give it to this store**. The store moves there by itself, without being offline.

The owner gets an email 14 days before the end and can ask again. Otherwise the store goes on, and others may use the server too.

**Before you go back to a version from before this part**: it counts stores and not copies, so it would think that there is more room than there is. Press
"Do not offer it any more" for each plan with reserved power, and wait until the page says that no store has it. If somebody has paid for it, do not go back.

### New versions, the test copy, and going back

**Not tried on a real server yet.** Until you do these steps, everything goes on as before.

GitHub makes the finished programs once, after all its checks are green. Each version has a number, which is the long number of the change on
GitHub. The copy and the real website use exactly the same programs, so what you have tried is what people get.

**Once, on GitHub**

1. In the project, open **Settings**, **Secrets and variables**, **Actions**, **Variables**. Add `FINISHED_PROGRAMS` with the value `on`. From then on,
   everybody can download the finished programs, as they can the project itself. They are searched for passwords first.
2. After the next change on `main` has green checks, open **Actions**. The run says "The number of this version is …".
3. Open your GitHub profile, **Packages**. There must be four, from `store-builder-api` to `store-builder-workspace`. If one says **Private**, open it,
   **Package settings**, **Change visibility**, **Public**. Otherwise the server cannot get it.

**Once, for the copy**

1. In Hostinger, add two entries of type `A` with your server's address: `copy.store` and `*.copy.store`.
2. On your own computer, in the project folder, with your own email:

   ```powershell
   python infra/copy/make_settings.py copy.store.garaadcommerce.tech you@example.com
   ```

3. Open the new file `.env.copy`, and write the number of the version after `VERSION=`.
4. In Dokploy, make a second **Compose** service named `store-copy`, like in step 4 above, but with the **Compose Path** `./infra/copy/compose.yaml` and
   everything from `.env.copy` in **Environment**. Put the file into your password manager, and delete it.

The copy has its own database, passwords, and network. It has no key of any service: its AI, product search, pictures, and emails are pretended,
and cost nothing. **Never give it a backup or a password of the real website.**

**Try a new version on the copy**

1. In the server's terminal, look how much memory is free. "available" must be at least 6 GB. If it is less, do not start the copy.

   ```bash
   free -h
   ```

2. In the copy's **Environment**, write the new number after `VERSION=`, save, and press **Deploy**.
3. In the terminal of the container `store-copy-api`, make an invented owner with a store. It takes some minutes, and does everything that an owner does:

   ```bash
   python -m store_builder.operator.invented
   ```

   It must end with "The store is online:" and an address. If it says "Stopped", the version is not good. The copy has one place for a store that is
   online, so take the old one offline first, or leave the new one out.
4. Sign in at `https://copy.store.garaadcommerce.tech` with the address and the password that it shows. Open the store, and order something.
5. Press **Stop** in Dokploy, so that the copy uses no memory.

**Give the real website finished programs (once)**

1. Make a backup, as in step 5 of this guide. It must say "BACKUP OK".
2. In the real service, set the **Compose Path** to `./infra/server/finished.yaml`, and add `VERSION=` with the number that you have tried.
3. Save, and press **Deploy**. Then check the website as in step 5. To undo this, set the old path again and press **Deploy**.

After that, a new version is only a new number after `VERSION=`, and **Deploy**. Write the number before into your notes each time.

**Go back**

1. In the real service, write the number of the version before after `VERSION=`, save, and press **Deploy**.
2. Open the website, one published store, and the newest order.

The database does not go back, so no order is lost. This works because a new version may only add something to the database, and a check on GitHub
refuses one that does not. You can go back to any version that has a number, but to none from before 2026-12-28.

### Restore a backup

This replaces everything in the database. Stop the `api`, `worker`, `previews`, and `shops` containers first. In the terminal of the
`store-builder-backup` container:

```bash
ls /backups
```

```bash
read -rs P && RESTORE_URI="mongodb://root:$P@store-builder-mongo:27017/?directConnection=true&authSource=admin" backup.sh restore /backups/THE-FILE.archive.gz; unset P
```

It waits silently for the `MONGO_ROOT_PASSWORD` from your password manager. Paste it and press Enter. At the end it must say "RESTORED".

Then press **Deploy**. Before anything opens, `store-builder-migrate` deletes again what people had deleted since that backup, and
everybody has to sign in again. Its log must say "A backup was restored. What had been deleted is deleted again."

### Bring everything back on an empty server

You need two things that must not be on the lost server: the newest two backup files with the same name (`….archive.gz` and
`….storefronts.tar.gz`), and the settings from your password manager.

1. Do steps 1 to 5 of this guide on the new server, with **the same settings** as before. Do not create an account.
2. Put both files into the folder `/root` of the new server, for example with Hostinger's file manager.
3. In Dokploy, stop the containers `store-builder-api`, `store-builder-worker`, `store-builder-previews`, and `store-builder-shops`.
4. In Hostinger's **Browser terminal**, copy the database's file to where the restore looks for it:

   ```bash
   docker cp /root/THE-FILE.archive.gz "$(docker ps -qf name=store-builder-backup):/backups/"
   ```

5. Unpack the files of the stores:

   ```bash
   docker run --rm --volumes-from "$(docker ps -aqf name=store-builder-worker | head -1)" -v /root:/from store-builder-mongo:server tar -xzf /from/THE-FILE.storefronts.tar.gz -C /data/storefronts
   ```

6. Restore the database as described above, in the terminal of `store-builder-backup`, and press **Deploy**.
7. Open the website and sign in. Published stores open again by themselves, one after another, within some minutes.

8. Look in your mailbox for emails with the subject "A store was deleted at once" that are **newer than the backup**. For each one, run its last line in
   the terminal of `store-builder-api`. It deletes that store again, because its owner wanted it gone for good:

   ```bash
   python -m store_builder.operator.command gone THE-NUMBER
   ```

Nobody knows what else people deleted after the newest backup, which is at most a day. Those people must ask again.

## Alarms

The address `https://api.store.garaadcommerce.tech/status` says `ok`, or `trouble` when something has stopped. To see what it is and what to
do first, run this in the terminal of `store-builder-api`:

```bash
python -m store_builder.health.status
```

Nobody looks at that address all the time, so a small program does, from **outside** this server: [watch.py](../watch/watch.py). It sends one
alarm when something has stopped, and one message when it is over. Its first place can be GitHub, which then writes you an email:
[watch.yml](../../.github/workflows/watch.yml). GitHub can be late, and stops after 60 days without changes in the project. A paid service that
watches an address can replace it at any time. It only needs the address above.

The storefront files that old store versions need are in the file with the same name that ends in `.storefronts.tar.gz`.
They are only needed on a new server.
