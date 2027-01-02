"""The words of every message, in English and Somali.

The Somali ones are used once LANGUAGES holds "so".
"""

from store_builder.core.database import Language
from store_builder.mail.base import Letter
from store_builder.mail.frames import Brand, look, parts_of

KINDS = (
    "confirm",
    "password",
    "new_email",
    "password_changed",
    "email_changed",
    "deletion_started",
    "deletion_withdrawn",
    "blocked",
    "join",
    "known",
    "payment_changed",
    "real_decided",
    "domain_lost",
    "second_on",
    "second_off",
    "second_spare",
    "second_removed",
    "plan_ends",
    "plan_late",
    "plan_offline",
    "plan_stopped",
    "plan_confirmed",
    "plan_refused",
    "credits_confirmed",
    "credits_refused",
    "credits_30",
    "credits_7",
    "credits_1",
    "room",
    "server_busy",
    "servers_full",
    "store_busy",
    "power_asked",
    "server_asked",
    "server_offer",
    "server_given",
    "server_ends",
    "supplier_changed",
    "delete_store",
    "store_gone",
    "gone_for_operator",
    "amount_low",
)
# kind: (subject, text). {link} is a one-time link, and {home} the address of Store Builder.
TEXTS: dict[Language, dict[str, tuple[str, str]]] = {
    "en": {
        "confirm": (
            "Confirm your email address",
            "Hello,\n\nopen this link to confirm your email address. After that you can publish "
            "your store.\n\n{link}\n\nThe link works once, for 24 hours. If you did not make an "
            "account, you can ignore this message.\n",
        ),
        "password": (
            "Set a new password",
            "Hello,\n\nsomebody asked for a new password for your account. Open this link to "
            "choose one.\n\n{link}\n\nThe link works once, for 60 minutes. If it was not you, "
            "ignore this message. Your password stays as it is.\n",
        ),
        "new_email": (
            "Confirm your new email address",
            "Hello,\n\nopen this link to use this address for your account.\n\n{link}\n\nThe link "
            "works once, for 24 hours. If you did not ask for it, you can ignore this message.\n",
        ),
        "password_changed": (
            "Your password was changed",
            "Hello,\n\nthe password of your account was changed, and all other devices were "
            "signed out.\n\nIf it was not you, set a new password now: {home}/forgot\n",
        ),
        "email_changed": (
            "Your email address was changed",
            "Hello,\n\nyour account now uses another email address. This one no longer works for "
            "signing in.\n\nIf it was not you, tell the person who runs Store Builder at once.\n",
        ),
        "deletion_started": (
            "Something will be deleted in 14 days",
            "Hello,\n\nyou asked to delete a store or your whole account. It is offline now, and "
            "will be deleted for good in 14 days.\n\nUntil then you can change your mind: "
            "{home}/account\n\nIf it was not you, change your password there too.\n",
        ),
        "deletion_withdrawn": (
            "Nothing will be deleted",
            "Hello,\n\nyou changed your mind, so nothing will be deleted. Your store stays offline "
            "until you put it back: {home}/workspaces\n",
        ),
        "blocked": (
            "Your account is blocked",
            "Hello,\n\nyour account is blocked, and your stores are offline. The reason, and what "
            "you can do, is on your account page: {home}/account\n\nYou can still download your "
            "data and delete your account.\n",
        ),
        "join": (
            "Finish your sign-up",
            "Hello,\n\nopen this link and type your password to finish your sign-up.\n\n{link}"
            "\n\nThe link works once, for 24 hours. If you did not ask for an account, you can "
            "ignore this message. The account disappears after 7 days.\n",
        ),
        "known": (
            "You already have an account",
            "Hello,\n\nsomebody tried to make an account with this address, but you already have "
            "one. Nothing has changed.\n\nSign in: {home}/sign-in\nNew password: {home}/forgot"
            "\n\nIf it was not you, you can ignore this message.\n",
        ),
        "payment_changed": (
            "Your payment details were changed",
            "Hello,\n\nthe way shoppers pay you was changed in one of your stores. Look at it: "
            "{home}/workspaces\n\nIf it was not you, set a new password now: {home}/forgot\n",
        ),
        "second_on": (
            "Your second step is on",
            "Hello,\n\nfrom now on, signing in also needs a code from your app. All other devices "
            "were signed out.\n\nIf it was not you, set a new password now: {home}/forgot\nThen "
            "tell the person who runs Store Builder.\n",
        ),
        "second_off": (
            "Your second step is off",
            "Hello,\n\nsigning in needs only your password again.\n\nIf it was not you, set a new "
            "password now: {home}/forgot\n",
        ),
        "second_spare": (
            "You have new spare codes",
            "Hello,\n\nyour account has new spare codes, and the old ones no longer work.\n\nIf it "
            "was not you, set a new password now: {home}/forgot\n",
        ),
        "second_removed": (
            "Your second step was removed",
            "Hello,\n\nthe person who runs Store Builder has switched off your second step, "
            "because somebody asked for it. Signing in needs only your password again.\n\nPlease "
            "switch it on again: {home}/account\n\nIf you did not ask for it, set a new password "
            "now: {home}/forgot\n",
        ),
        "server_busy": (
            "One of your servers is very busy",
            "Hello,\n\none of your servers has been very busy for 10 minutes. Store Builder moves "
            "the busiest store to another server, if there is room. Which server it is: "
            "{home}/operator/servers\n\nThis message comes once, until the server is calm "
            "again.\n",
        ),
        "servers_full": (
            "You need another server",
            "Hello,\n\none of your servers is very busy, and no other one has room. All stores "
            "stay online, but they can be slow. Add a server here: {home}/operator/servers\n\n"
            "This message comes once, until the server is calm again.\n",
        ),
        "store_busy": (
            "{name} had many visitors",
            "Hello,\n\nso many people came to {name} that some had to wait a moment. Your store "
            "stays open, and there is no limit for visitors.\n\nWith reserved power, it stays "
            "fast also when others are busy: {home}/account/plan\n\nYou do not have to do "
            "anything. This message comes at most once a week.\n",
        ),
        "power_asked": (
            "Somebody wants reserved power",
            "Hello,\n\nan owner wants a plan with reserved power, and there is no room for it now. "
            "Who it is, and how full your servers are: {home}/operator/servers\n",
        ),
        "server_asked": (
            "Somebody asks for their own server",
            "Hello,\n\nan owner asks for a server that only their store uses. Name a price, or say "
            "no: {home}/operator/servers\n\nDo not buy a server before their payment has "
            "arrived.\n",
        ),
        "server_offer": (
            "The price for your own store server",
            "Hello,\n\nyou asked for a server for {name} alone. The price, and how to pay, is on "
            "this page: {home}/account/plan\n",
        ),
        "server_given": (
            "{name} has its own server",
            "Hello,\n\n{name} moves to its own server now. It stays online, with the same "
            "address and design. Until when it is paid: {home}/account/plan\n",
        ),
        "server_ends": (
            "Your own store server ends soon",
            "Hello,\n\nthe paid time for the own server of {name} ends in 14 days or less. To "
            "keep it, ask for it again: {home}/account/plan\n\nOtherwise your store goes on "
            "without a break on a shared server. Nothing is deleted.\n",
        ),
        "room": (
            "There is room for your store",
            "Hello,\n\nyou wanted to know when there is room for another store. There is some "
            "now: {home}/account/plan\n\nWe keep no place for you, so somebody else may be "
            "faster. This message comes once.\n",
        ),
        "plan_ends": (
            "Your plan ends soon",
            "Hello,\n\nyour plan for Store Builder ends soon. The day, and how to go on, is on "
            "this page: {home}/account/plan\n\nNothing is taken from you automatically.\n",
        ),
        "plan_late": (
            "Your plan has ended",
            "Hello,\n\nyour plan for Store Builder has ended. Everything still works for some "
            "days. The day on which your stores go offline is on this page, and you can choose a "
            "plan there: {home}/account/plan\n\nNothing is deleted.\n",
        ),
        "plan_offline": (
            "Your stores go offline soon",
            "Hello,\n\nyour plan for Store Builder has ended, and your stores go offline soon. "
            "The day is on this page. With a plan, they stay online: {home}/account/plan\n\n"
            "Nothing is deleted.\n",
        ),
        "plan_stopped": (
            "Your stores are offline",
            "Hello,\n\nyour plan has ended, so your stores are offline now. Nothing is "
            "deleted. You can still finish open orders, download your data, and leave.\n\nWith a "
            "plan, your stores come back by themselves: {home}/account/plan\n",
        ),
        "plan_confirmed": (
            "Your payment has arrived",
            "Hello,\n\nthank you. Your plan is paid. If your idea or your store waits for it, go "
            "on with it here. The page also says until when your plan runs: {home}/account/plan\n",
        ),
        "plan_refused": (
            "We could not find your payment",
            "Hello,\n\nyour payment for Store Builder was not confirmed. The reason, and how to "
            "try again, is on this page: {home}/account/plan\n",
        ),
        "credits_confirmed": (
            "Your credits have arrived",
            "Hello,\n\nthank you. Your payment has arrived, and your new credits are there. Until "
            "when they last is on this page: {home}/account/credits\n",
        ),
        "credits_refused": (
            "We could not find your payment",
            "Hello,\n\nyour payment for more credits was not confirmed. The reason, and how to try "
            "again, is on this page: {home}/account/credits\n",
        ),
        "credits_30": (
            "In 30 days, AI work needs a plan",
            "Hello,\n\nin 30 days, AI work and publishing in Store Builder need a paid plan. AI "
            "work then costs credits, which come with each plan.\n\nWithout a plan, nothing is "
            "deleted. Stores that are online stay online for some more days. Work by hand, open "
            "orders, downloading, and leaving go on.\n\nThe exact day, and all plans with their "
            "prices: {home}/account/plan\n",
        ),
        "credits_7": (
            "In a week, AI work needs a plan",
            "Hello,\n\nin a week, AI work and publishing in Store Builder need a paid plan. AI "
            "work then costs credits, which come with each plan.\n\nWithout a plan, nothing is "
            "deleted. Stores that are online stay online for some more days. Work by hand, open "
            "orders, downloading, and leaving go on.\n\nThe exact day, and all plans with their "
            "prices: {home}/account/plan\n",
        ),
        "credits_1": (
            "Tomorrow, AI work needs a plan",
            "Hello,\n\ntomorrow, AI work and publishing in Store Builder need a paid plan. AI "
            "work then costs credits, which come with each plan.\n\nWithout a plan, nothing is "
            "deleted. Stores that are online stay online for some more days. Work by hand, open "
            "orders, downloading, and leaving go on.\n\nThe exact day, and all plans with their "
            "prices: {home}/account/plan\n",
        ),
        "domain_lost": (
            "Your web address no longer leads to your store",
            "Hello,\n\nthe web address of one of your stores has led elsewhere for a day. Shoppers "
            "find your store at its old address again. Did you forget to pay for the address, or "
            "change where it leads?\n\nLook at it under “Publish”: {home}/workspaces\n",
        ),
        "supplier_changed": (
            "Something has changed at your suppliers",
            "Hello,\n\nsomething has changed at the supplier of at least one of your products. "
            "Open your store, and look at “Products”: {home}/workspaces\n\nWe have changed nothing "
            "in your store. You decide what to do. This message comes at most once a day.\n",
        ),
        "real_decided": (
            "An answer about real orders",
            "Hello,\n\nthere is a decision about real orders in one of your stores. You find it "
            "under “Payment and delivery”: {home}/workspaces\n",
        ),
        "delete_store": (
            "Delete a store for good?",
            "Hello,\n\nyou asked to delete your store “{name}” at once. Nothing has changed yet. "
            "Open this link to see what would be deleted, and to confirm it.\n\n{link}\n\nThe "
            "link works once, for 60 minutes, and only while you are signed in. After that, "
            "nobody can bring the store back.\n\nThis was not you? Then somebody knows your "
            "password. Your store is safe without this link. Choose a new password now: "
            "{home}/forgot\n",
        ),
        "store_gone": (
            "Your store is deleted for good",
            "Hello,\n\nthe store that you wanted to delete is gone, with its products, pictures, "
            "orders, and receipts. Your account and your other stores have not changed.\n\nOur "
            "safety copies still hold it for up to 14 days. Nobody uses them for anything else.\n",
        ),
        "amount_low": (
            "Most of your emails are used",
            "Hello,\n\n80 of 100 emails that your plan at the email service allows are used, for "
            "this day or this month. The rest is kept for signing in and safety. All others "
            "wait.\n\nThe numbers: {home}/operator/mail\n\nIf this happens often, choose a "
            "bigger plan there. Nothing is bought by itself.\n",
        ),
        "gone_for_operator": (
            "A store was deleted at once",
            "Hello,\n\nan owner has deleted a store at once. You do not have to do anything now. "
            "Keep this email for 14 days.\n\nOnly if you ever restore an older backup on a new "
            "server, run this there, so that the store does not come back:\n\n"
            "python -m store_builder.operator.command gone {number}\n",
        ),
    },
    "so": {
        "confirm": (
            "Xaqiiji ciwaanka iimaylkaaga",
            "Salaan,\n\nfur linkigan si aad u xaqiijiso ciwaanka iimaylkaaga. Kaddib waxaad "
            "daabici kartaa dukaankaaga.\n\n{link}\n\nLinkigu hal mar ayuu shaqeeyaa, muddo 24 "
            "saacadood ah. Haddii aanad akoon samaysan, iska dhaaf fariintan.\n",
        ),
        "password": (
            "Samee furaha sirta ah oo cusub",
            "Salaan,\n\nqof ayaa codsaday furaha sirta ah oo cusub oo akoonkaaga ah. Fur linkigan "
            "si aad mid u doorato.\n\n{link}\n\nLinkigu hal mar ayuu shaqeeyaa, muddo 60 daqiiqo "
            "ah. Haddii aanad adigu codsan, iska dhaaf fariintan. Furahaaga sirta ah isma "
            "beddelayo.\n",
        ),
        "new_email": (
            "Xaqiiji ciwaanka iimaylka cusub",
            "Salaan,\n\nfur linkigan si ciwaankan loogu isticmaalo akoonkaaga.\n\n{link}\n\n"
            "Linkigu hal mar ayuu shaqeeyaa, muddo 24 saacadood ah. Haddii aanad codsan, iska "
            "dhaaf fariintan.\n",
        ),
        "password_changed": (
            "Furahaaga sirta ah waa la beddelay",
            "Salaan,\n\nfuraha sirta ah ee akoonkaaga waa la beddelay, qalabkii kale oo dhanna waa "
            "laga saaray.\n\nHaddii aanad adigu beddelin, hadda samee mid cusub: {home}/forgot\n",
        ),
        "email_changed": (
            "Ciwaanka iimaylkaaga waa la beddelay",
            "Salaan,\n\nakoonkaagu hadda wuxuu isticmaalaa ciwaan iimayl oo kale. Kan laguma geli "
            "karo mar dambe.\n\nHaddii aanad adigu beddelin, isla markiiba u sheeg qofka maamula "
            "Store Builder.\n",
        ),
        "deletion_started": (
            "Wax ayaa la tirtiri doonaa 14 maalmood gudahood",
            "Salaan,\n\nwaxaad codsatay in la tirtiro dukaan ama akoonkaaga oo dhan. Hadda waa "
            "xiran yahay, 14 maalmood kaddibna si joogto ah ayaa loo tirtiri doonaa.\n\nIlaa "
            "markaas waad ka noqon kartaa: {home}/account\n\nHaddii aanad adigu codsan, halkaas "
            "ka beddel furahaaga sirta ah.\n",
        ),
        "deletion_withdrawn": (
            "Waxba lama tirtiri doono",
            "Salaan,\n\nwaad ka noqotay, markaa waxba lama tirtiri doono. Dukaankaagu wuu xirnaan "
            "doonaa ilaa aad dib u furto: {home}/workspaces\n",
        ),
        "blocked": (
            "Akoonkaaga waa la xannibay",
            "Salaan,\n\nakoonkaaga waa la xannibay, dukaamadaaduna waa xiran yihiin. Sababta, iyo "
            "waxa aad samayn karto, waxay ku yaalliin bogga akoonkaaga: {home}/account\n\nWeli "
            "waad soo dejisan kartaa xogtaada oo tirtiri kartaa akoonkaaga.\n",
        ),
        "join": (
            "Dhammaystir samaynta akoonka",
            "Salaan,\n\nfur linkigan oo qor furahaaga sirta ah si aad u dhammaystirto samaynta "
            "akoonka.\n\n{link}\n\nLinkigu hal mar ayuu shaqeeyaa, muddo 24 saacadood ah. Haddii "
            "aanad akoon codsan, iska dhaaf fariintan. Akoonku wuu baaba'ayaa 7 maalmood "
            "kaddib.\n",
        ),
        "known": (
            "Hore ayaad akoon u leedahay",
            "Salaan,\n\nqof ayaa isku dayay inuu akoon ku sameeyo ciwaankan, laakiin hore ayaad "
            "mid u leedahay. Waxba isma beddelin.\n\nSoo gal: {home}/sign-in\nFuraha sirta ah oo "
            "cusub: {home}/forgot\n\nHaddii aanad adigu ahayn, iska dhaaf fariintan.\n",
        ),
        "payment_changed": (
            "Faahfaahinta lacag bixintaada waa la beddelay",
            "Salaan,\n\nsida iibsadayaashu kuu bixiyaan lacagta ayaa laga beddelay mid ka mid ah "
            "dukaamadaada. Eeg: {home}/workspaces\n\nHaddii aanad adigu beddelin, hadda samee "
            "furaha sirta ah oo cusub: {home}/forgot\n",
        ),
        "second_on": (
            "Tallaabadaada labaad way shaqaynaysaa",
            "Salaan,\n\nhadda ka dib gelitaanku wuxuu sidoo kale u baahan yahay kood ka yimid "
            "app-kaaga. Qalabka kale oo dhan waa laga saaray.\n\nHaddii aanad adigu ahayn, hadda "
            "samee furaha sirta ah oo cusub: {home}/forgot\nKaddib u sheeg qofka maamula Store "
            "Builder.\n",
        ),
        "second_off": (
            "Tallaabadaada labaad waa la damiyay",
            "Salaan,\n\ngelitaanku mar kale wuxuu u baahan yahay oo keliya furahaaga sirta ah.\n\n"
            "Haddii aanad adigu ahayn, hadda samee furaha sirta ah oo cusub: {home}/forgot\n",
        ),
        "second_spare": (
            "Waxaad haysataa koodhadh dheeraad ah oo cusub",
            "Salaan,\n\nakoonkaagu wuxuu leeyahay koodhadh dheeraad ah oo cusub, kuwii horena ma "
            "shaqeeyaan.\n\nHaddii aanad adigu ahayn, hadda samee furaha sirta ah oo cusub: "
            "{home}/forgot\n",
        ),
        "second_removed": (
            "Tallaabadaada labaad waa la saaray",
            "Salaan,\n\nqofka maamula Store Builder ayaa damiyay tallaabadaada labaad, sababtoo ah "
            "qof ayaa codsaday. Gelitaanku wuxuu u baahan yahay oo keliya furahaaga sirta ah.\n\n"
            "Fadlan mar kale shid: {home}/account\n\nHaddii aanad codsan, hadda samee furaha sirta "
            "ah oo cusub: {home}/forgot\n",
        ),
        "server_busy": (
            "Mid ka mid ah server-radaada aad buu u mashquulsan yahay",
            "Salaan,\n\nmid ka mid ah server-radaada ayaa 10 daqiiqo aad u mashquulsanaa. Store "
            "Builder wuxuu dukaanka ugu mashquulsan u wareejinayaa server kale, haddii boos jiro. "
            "Server-kee weeye: {home}/operator/servers\n\nFarriintani hal mar ayay timaaddaa, "
            "ilaa server-ku dego.\n",
        ),
        "servers_full": (
            "Waxaad u baahan tahay server kale",
            "Salaan,\n\nmid ka mid ah server-radaada aad buu u mashquulsan yahay, mid kale oo boos "
            "lehna ma jiro. Dukaamada oo dhan way furan yihiin, laakiin way gaabin karaan. Halkan "
            "ku dar server: {home}/operator/servers\n\nFarriintani hal mar ayay timaaddaa, ilaa "
            "server-ku dego.\n",
        ),
        "store_busy": (
            "{name} dad badan ayaa booqday",
            "Salaan,\n\ndad aad u badan ayaa yimid {name}, markaa qaar ayaa wax yar sugay. "
            "Dukaankaagu wuu furan yahay, xad booqdayaalna ma jiro.\n\nAwood kuu gaar ah ayuu ku "
            "sii dhaqsan karaa xitaa marka kuwa kale mashquul yihiin: {home}/account/plan\n\n"
            "Waxba kama rabno inaad samayso. Farriintani ugu badnaan toddobaadkii hal mar ayay "
            "timaaddaa.\n",
        ),
        "power_asked": (
            "Qof ayaa rabaa awood gaar ah",
            "Salaan,\n\nmilkiile ayaa rabaa qorshe leh awood gaar ah, hadda se boos uma jiro. Waa "
            "kuma, iyo sida server-radaadu u buuxaan: {home}/operator/servers\n",
        ),
        "server_asked": (
            "Qof ayaa codsanaya server u gaar ah",
            "Salaan,\n\nmilkiile ayaa codsanaya server dukaankiisa oo keliya isticmaalo. Qiime u "
            "sheeg, ama diid: {home}/operator/servers\n\nHa iibsan server ka hor inta aanay lacag "
            "bixintiisu iman.\n",
        ),
        "server_offer": (
            "Qiimaha server-ka dukaankaaga u gaarka ah",
            "Salaan,\n\nwaxaad codsatay server u gaar ah {name}. Qiimaha iyo sida loo bixiyo "
            "waxay ku yaalliin boggan: {home}/account/plan\n",
        ),
        "server_given": (
            "{name} wuxuu leeyahay server u gaar ah",
            "Salaan,\n\n{name} hadda wuxuu u guurayaa server-kiisa. Wuu sii furnaanayaa, "
            "cinwaankii iyo naqshaddii isku mid ah. Ilaa goorma ayuu bixsan yahay: "
            "{home}/account/plan\n",
        ),
        "server_ends": (
            "Server-ka dukaankaaga u gaarka ah dhowaan ayuu dhammaanayaa",
            "Salaan,\n\nwakhtiga la bixiyay ee server-ka u gaarka ah {name} wuxuu dhammaanayaa 14 "
            "maalmood gudahood. Si aad u sii haysato, mar kale codso: {home}/account/plan\n\n"
            "Haddii kale dukaankaagu hakad la'aan ayuu ugu sii shaqaynayaa server la wadaago. "
            "Waxba lama tirtiro.\n",
        ),
        "room": (
            "Boos ayaa u bannaan dukaankaaga",
            "Salaan,\n\nwaxaad rabtay inaad ogaato marka uu boos u bannaanaado dukaan kale. "
            "Hadda waa la helayaa: {home}/account/plan\n\nBoos kuma hayno, markaa qof kale ayaa "
            "kaa hormari kara. Farriintani hal mar ayay timaaddaa.\n",
        ),
        "plan_ends": (
            "Qorshahaagu dhowaan ayuu dhammaanayaa",
            "Salaan,\n\nqorshahaaga Store Builder dhowaan ayuu dhammaanayaa. Maalinta, iyo sida "
            "aad u sii wadi karto, waxay ku yaalliin boggan: {home}/account/plan\n\nWax si toos ah "
            "lagaama qaado.\n",
        ),
        "plan_late": (
            "Qorshahaagu wuu dhammaaday",
            "Salaan,\n\nqorshahaaga Store Builder wuu dhammaaday. Wax walba way sii shaqeynayaan "
            "dhowr maalmood. Maalinta ay dukaamadaadu xirmayaan boggan ayay ku qoran tahay, "
            "halkaas ayaadna qorshe ka dooran kartaa: {home}/account/plan\n\nWaxba lama "
            "tirtiro.\n",
        ),
        "plan_offline": (
            "Dukaamadaadu dhowaan way xirmayaan",
            "Salaan,\n\nqorshahaaga Store Builder wuu dhammaaday, dukaamadaaduna dhowaan way "
            "xirmayaan. Maalintu boggan ayay ku qoran tahay. Haddii aad qorshe haysato, way "
            "furnaanayaan: {home}/account/plan\n\nWaxba lama tirtiro.\n",
        ),
        "plan_stopped": (
            "Dukaamadaadu way xiran yihiin",
            "Salaan,\n\nqorshahaagu wuu dhammaaday, markaa dukaamadaadu hadda way xiran yihiin. "
            "Waxba lama tirtirin. Weli waad dhammaystiri kartaa dalabyada furan, soo dejisan "
            "kartaa xogtaada, oo bixi kartaa.\n\nMarkaad qorshe haysato, dukaamadaadu iskood "
            "ayay u soo noqdaan: {home}/account/plan\n",
        ),
        "plan_confirmed": (
            "Lacag bixintaadu way timid",
            "Salaan,\n\nmahadsanid. Qorshahaaga waa la bixiyay. Haddii fikraddaada ama "
            "dukaankaagu sugayo, halkan ka sii wad. Boggu wuxuu kaloo sheegayaa ilaa "
            "goorma qorshuhu socdo: {home}/account/plan\n",
        ),
        "plan_refused": (
            "Ma helin lacag bixintaada",
            "Salaan,\n\nlacag bixintaadii Store Builder lama xaqiijin. Sababta, iyo sida aad mar "
            "kale isugu dayi karto, waxay ku yaalliin boggan: {home}/account/plan\n",
        ),
        "credits_confirmed": (
            "Dhibcahaagii way yimaadeen",
            "Salaan,\n\nmahadsanid. Lacag bixintaadu way timid, dhibcahaaga cusubna way joogaan. "
            "Ilaa goorma ay soconayaan waxay ku taallaa boggan: {home}/account/credits\n",
        ),
        "credits_refused": (
            "Ma helin lacag bixintaada",
            "Salaan,\n\nlacag bixintaadii dhibco dheeraad ah lama xaqiijin. Sababta, iyo sida aad "
            "mar kale isugu dayi karto, waxay ku yaalliin boggan: {home}/account/credits\n",
        ),
        "credits_30": (
            "30 maalmood gudahood shaqada AI waxay u baahan tahay qorshe",
            "Salaan,\n\n30 maalmood ka dib shaqada AI iyo daabacaadda Store Builder waxay u baahan "
            "doonaan qorshe la bixiyay. Shaqada AI markaas waxay ku kacaysaa dhibco, kuwaas oo la "
            "yimaada qorshe kasta.\n\nQorshe la'aan waxba lama tirtiro. Dukaamada online ka ah "
            "waxay sii ahaanayaan dhowr maalmood oo kale. Shaqada gacanta, dalabyada furan, "
            "soo dejinta, iyo ka tagiddu way sii socdaan.\n\nMaalinta saxda ah iyo dhammaan "
            "qorshayaasha oo qiimahoodu la socdo: {home}/account/plan\n",
        ),
        "credits_7": (
            "Toddobaad gudihiis shaqada AI waxay u baahan tahay qorshe",
            "Salaan,\n\ntoddobaad ka dib shaqada AI iyo daabacaadda Store Builder waxay u baahan "
            "doonaan qorshe la bixiyay. Shaqada AI markaas waxay ku kacaysaa dhibco, kuwaas oo la "
            "yimaada qorshe kasta.\n\nQorshe la'aan waxba lama tirtiro. Dukaamada online ka ah "
            "waxay sii ahaanayaan dhowr maalmood oo kale. Shaqada gacanta, dalabyada furan, "
            "soo dejinta, iyo ka tagiddu way sii socdaan.\n\nMaalinta saxda ah iyo dhammaan "
            "qorshayaasha oo qiimahoodu la socdo: {home}/account/plan\n",
        ),
        "credits_1": (
            "Berri shaqada AI waxay u baahan tahay qorshe",
            "Salaan,\n\nberri shaqada AI iyo daabacaadda Store Builder waxay u baahan "
            "doonaan qorshe la bixiyay. Shaqada AI markaas waxay ku kacaysaa dhibco, kuwaas oo la "
            "yimaada qorshe kasta.\n\nQorshe la'aan waxba lama tirtiro. Dukaamada online ka ah "
            "waxay sii ahaanayaan dhowr maalmood oo kale. Shaqada gacanta, dalabyada furan, "
            "soo dejinta, iyo ka tagiddu way sii socdaan.\n\nMaalinta saxda ah iyo dhammaan "
            "qorshayaasha oo qiimahoodu la socdo: {home}/account/plan\n",
        ),
        "domain_lost": (
            "Ciwaankaaga webka mar dambe kuma hagayo dukaankaaga",
            "Salaan,\n\nciwaanka webka ee mid ka mid ah dukaamadaadu maalin ayuu meel kale u "
            "hagayay. Macaamiishu waxay mar kale dukaankaaga ka helayaan ciwaankiisii hore. Ma "
            "ilowday inaad bixiso, mise waad beddeshay halka uu u hagayo?\n\nKa eeg “Publish”: "
            "{home}/workspaces\n",
        ),
        "supplier_changed": (
            "Wax baa iska beddelay alaab-qeybiyeyaashaada",
            "Salaan,\n\nwax baa iska beddelay alaab-qeybiyaha ugu yaraan mid ka mid ah "
            "alaabtaada. Fur dukaankaaga oo eeg “Products”: {home}/workspaces\n\nWaxba kama "
            "beddelin dukaankaaga. Adiga ayaa go'aansanaya waxa la samaynayo. Farriintani ugu "
            "badnaan hal mar ayay maalintii timaaddaa.\n",
        ),
        "real_decided": (
            "Jawaab ku saabsan dalabyada dhabta ah",
            "Salaan,\n\nwaxaa la go'aamiyay dalabyada dhabta ah ee mid ka mid ah dukaamadaada. "
            "Waxaad ka heli doontaa “Payment and delivery”: {home}/workspaces\n",
        ),
        "delete_store": (
            "Dukaan ma si joogto ah loo tirtiraa?",
            "Salaan,\n\nwaxaad codsatay in dukaankaaga “{name}” isla markiiba la tirtiro. Weli "
            "waxba isma beddelin. Fur linkigan si aad u aragto waxa la tirtiri doono, oo aad u "
            "xaqiijiso.\n\n{link}\n\nLinkigu hal mar ayuu shaqeeyaa, muddo 60 daqiiqo ah, oo "
            "keliya markaad akoonkaaga ku jirto. Intaas kaddib cidna dukaanka ma soo celin "
            "karto.\n\nAdigu ma ahayn? Markaa qof ayaa yaqaan furahaaga sirta ah. Linkigan "
            "la'aantiis dukaankaagu waa badqabaa. Hadda dooro fure cusub: {home}/forgot\n",
        ),
        "store_gone": (
            "Dukaankaagii si joogto ah ayaa loo tirtiray",
            "Salaan,\n\ndukaankii aad rabtay in la tirtiro wuu baxay, isaga iyo alaabtiisii, "
            "sawirradiisii, dalabyadiisii, iyo rasiidhadiisii. Akoonkaaga iyo dukaamadaada kale "
            "isma beddelin.\n\nNuqulladayada badbaadada ayaa weli haya ilaa 14 maalmood. Cidna "
            "wax kale uma isticmaasho.\n",
        ),
        "amount_low": (
            "Inta badan iimayladaada waa la isticmaalay",
            "Salaan,\n\n100kii iimayl ee qorshahaagu oggol yahay 80 ayaa la isticmaalay, maalintan "
            "ama bishan. Inta hartay waxaa loo hayaa soo galista iyo badbaadada. Kuwa kale way "
            "sugayaan.\n\nLambarrada: {home}/operator/mail\n\nHaddii ay tani badanaa dhacdo, dooro "
            "qorshe ka weyn. Waxba iskood uma iibsadaan.\n",
        ),
        "gone_for_operator": (
            "Dukaan ayaa isla markiiba la tirtiray",
            "Salaan,\n\nmilkiile ayaa dukaan isla markiiba tirtiray. Hadda waxba looma baahna "
            "inaad samayso. Iimaylkan hay 14 maalmood.\n\nKeliya haddii aad waligaa nuqul hore "
            "ku soo celiso server cusub, halkaas ku socodsii amarkan, si aanu dukaanku u soo "
            "noqon:\n\npython -m store_builder.operator.command gone {number}\n",
        ),
    },
}

HELLO: dict[Language, str] = {"en": "Hello,", "so": "Salaan,"}
STOP: dict[Language, str] = {
    "en": "Do not send me these emails any more: {link}",
    "so": "Iimayladan ha ii soo dirin mar dambe: {link}",
}
STOCK: dict[Language, dict[str, str]] = {
    "en": {
        "one": "{store}: 1 product is running out",
        "more": "{store}: {count} products are running out",
        "text": "after the last orders, only a few pieces are left of these:",
        "left": "{count} left",
        "out": "Sold out",
        "look": "Look at your stock: {address}",
        "end": "You get this email because you work with products of {store}. It comes at most "
        "once a day.",
    },
    "so": {
        "one": "{store}: 1 alaab ayaa dhammaanaysa",
        "more": "{store}: {count} alaabood ayaa dhammaanaya",
        "text": "dalabyadii ugu dambeeyay kaddib, kuwan wax yar ayaa ka haray:",
        "left": "{count} ayaa haray",
        "out": "Way dhammaatay",
        "look": "Eeg kaydkaaga: {address}",
        "end": "Iimaylkan waxaad ku heshay maadaama aad ka shaqayso alaabta {store}. Maalintii "
        "ugu badnaan hal mar ayuu yimaadaa.",
    },
}
WEEK: dict[Language, dict[str, str]] = {
    "en": {
        "subject": "{store}: your last week",
        "title": "Monday to Sunday",
        "tests": "Your store takes test orders only, so these are numbers of tests.",
        "orders": "Orders",
        "sales": "Sales",
        "visitors": "Visitors",
        "best": "Sold most",
        "before": "{value} (the week before: {before})",
        "look": "Open your dashboard: {address}",
        "end": "You get this email because you asked for the week of {store}.",
    },
    "so": {
        "subject": "{store}: toddobaadkaagii la soo dhaafay",
        "title": "Isniin ilaa Axad",
        "tests": "Dukaankaagu wuxuu qaataa dalabyo tijaabo ah oo keliya, markaa lambarradani waa "
        "kuwo tijaabo ah.",
        "orders": "Dalabyo",
        "sales": "Iib",
        "visitors": "Booqdayaal",
        "best": "Ugu iib badnaa",
        "before": "{value} (toddobaadkii ka horreeyay: {before})",
        "look": "Fur shaashaddaada guud: {address}",
        "end": "Iimaylkan waxaad ku heshay maadaama aad codsatay toddobaadka {store}.",
    },
}
# To readers of a newsletter.
NEWS: dict[Language, dict[str, str]] = {
    "en": {
        "confirm_subject": "{store}: do you want its newsletter?",
        "confirm": "you ticked “Tell me about new things” when you ordered at {store}. Do you want "
        "these emails? At most 4 a month.",
        "yes": "Look, and say yes: {address}",
        "ignore": "If you do not want them, do nothing. Then your address is deleted after 7 days.",
        "visit": "Visit the store: {address}",
        "why": "You get this email because you asked {store} for it.",
        "leave": "No more of them, at once: {link}",
    },
    "so": {
        "confirm_subject": "{store}: ma rabtaa warsidihiisa?",
        "confirm": "waxaad calaamadisay “Ii sheeg waxyaabaha cusub” markaad wax ka dalbatay "
        "{store}. Ma rabtaa iimayladan? Bishii ugu badnaan 4.",
        "yes": "Eeg, oo dheh haa: {address}",
        "ignore": "Haddii aanad rabin, waxba ha samayn. Ciwaankaaga waxaa la tirtirayaa 7 maalmood "
        "kaddib.",
        "visit": "Booqo dukaanka: {address}",
        "why": "Iimaylkan waxaad ku heshay maadaama aad ka codsatay {store}.",
        "leave": "Mar dambe ha iman, isla markiiba: {link}",
    },
}
# To owners and helpers, about new orders. Never with anything about the shopper.
ORDERS: dict[Language, dict[str, str]] = {
    "en": {
        "subject": "{store}: new order {number}, {total}",
        "one": "somebody has ordered in your store. Order {number}:",
        "total": "Total: {total}",
        "direct": "The shopper pays you directly, with {service}. Look whether the money has "
        "arrived before you send anything.",
        "cash": "The shopper pays in cash, when they get it.",
        "canceled": "This order is canceled already. You do not have to do anything.",
        "look": "See the order, and whom it is for: {address}",
        "one_more": "{store}: 1 more new order",
        "more": "{store}: {count} more new orders",
        "many": "many people have ordered in the same hour, so here are the others together.",
        "line": "Order {number}: {total}",
        "end": "You get this email because you work with orders of {store}.",
    },
    "so": {
        "subject": "{store}: dalab cusub {number}, {total}",
        "one": "qof ayaa wax ka dalbaday dukaankaaga. Dalabka {number}:",
        "total": "Wadarta: {total}",
        "direct": "Macmiilku si toos ah ayuu lacagta kuugu soo dirayaa, {service}. Hubi in "
        "lacagtu timid ka hor intaadan waxba dirin.",
        "cash": "Macmiilku lacag caddaan ah ayuu bixinayaa markuu helo.",
        "canceled": "Dalabkan mar hore ayaa la joojiyay. Waxba looma baahna inaad samayso.",
        "look": "Eeg dalabka iyo cidda uu u yahay: {address}",
        "one_more": "{store}: 1 dalab cusub oo kale",
        "more": "{store}: {count} dalab cusub oo kale",
        "many": "dad badan ayaa isla saacaddaas wax dalbaday, markaa kuwa kale waa kuwan oo wada "
        "jira.",
        "line": "Dalabka {number}: {total}",
        "end": "Iimaylkan waxaad ku heshay maadaama aad ka shaqayso dalabyada {store}.",
    },
}


def write(
    kind: str, language: Language, to: str, link: str, home: str, name: str = "", number: str = ""
) -> Letter:
    subject, text = TEXTS[language][kind]
    subject = subject.format(name=name)
    said = text.format(link=link, home=home, name=name, number=number)
    look_of_it = look(parts_of(said, home, language), Brand("Store Builder"), language, subject)
    return Letter(to, subject, said + "\nStore Builder\n", look_of_it)
