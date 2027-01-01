/**
 * The legal texts, as drafts until the operator approves them. What stands in [brackets] is not decided yet.
 *
 * When a text changes in its meaning, give it a new version and say in `changes` what is new. Nobody outside sees
 * a version before the operator has approved it with TERMS_VERSION in the server's settings (lib/legal.ts).
 */

export const LEGAL_VERSION = "2026-12-27";

export type LegalText = { title: string; parts: (readonly [title: string, text: string])[] };
type Both = Record<"en" | "so", LegalText>;

export const changes: Record<"en" | "so", string> = {
  en: "These are our first terms and our first privacy page.",
  so: "Kuwani waa shuruudahayagii ugu horreeyay iyo boggayagii asturnaanta ee ugu horreeyay.",
};

/** {name}, {country}, and {email} are the operator's, from the server's settings. */
export const privacy: Both = {
  en: {
    title: "Privacy",
    parts: [
      ["Who is responsible", "{name}, {country}, runs Store Builder. You can write to {email}."],
      ["What we collect from store owners", "Your email address, your password in a form that nobody can read, your language, and when you agreed to our terms. Everything you write or upload for your stores: briefs, brands, products, pictures, and requests to change something. From your own photos and your logo we take out everything that is hidden in the file, such as the place and the time, before we keep them. We also keep the day on which you said that you may use them. The name, email address, and phone number that you give for a store's contact page. If you give none before you publish, we use the store's name and your account's email address. These are public. A few words about the device that you sign in with, such as “Chrome on Android”, and the day when it was last used, so that you can see where you are signed in. If you use a second step: fingerprints of your spare codes. If your stores stay online after your plan has ended, we count these days. If you invite helpers, we keep their email address and what they may do. What your products cost you, and what you tell us about shipping and customs. Only you see these numbers. For each day we count how many people came to your store. We do not keep who they were. If you ask for more power or for a server of your own: what you asked for, and the number of your payment. If something in your store could be against our rules: that place in your text, what you tell us about it, and our decision."],
      ["What we collect from shoppers", "For a test order: name and email address. For a real order: name, phone number, address, email address if they give one, how they pay, and the number of the payment. Never a card number, a PIN, or a code. All of it is for the owner of that store, who is responsible for it, and we keep it for the owner. If a company wants its name and tax number on the receipt, they stay there as long as the store keeps its receipts. A private name is on no receipt. If a discount works only once for each phone number, we keep a fingerprint of the number until 30 days after the discount. If somebody reports a store, we keep what they write. If a store has a newsletter, and you tick an empty box and confirm it by email, we keep your address for it until you stop it, with one press."],
      ["What we collect from everybody", "Your internet address, for a short time, to stop attacks. Two cookies that keep you signed in and remember your language and colors. We do not follow you, show no advertising, and sell nothing."],
      ["Why, and on which basis", "To give you the service that you signed up for (contract). To keep it safe (our duty to protect data). For everything else we would ask you first."],
      ["Who receives data", "Our servers: Hostinger. Texts for your brand and products: DeepInfra, which does not keep them or learn from them. Pictures: Cloudflare. Only if you say yes: Cloudflare also gets smaller copies of your own photos, to suggest names for them. Product search: API.SH, which asks Alibaba. Exchange rates come from ExchangeRate-API, which learns nothing about you. Emails: Lettr, which delivers them through SparkPost. We do not follow whether you open an email. If you pay for your plan with a digital coin: ChainPayments, which gets a random number and the price, and sees the wallet that pays. They get only what they need, and never your password."],
      ["In which countries", "Our server: [the country of the server]. DeepInfra: the United States. Lettr: the European Union. Cloudflare works in several countries. SparkPost and API.SH do not name one to us. So your data can also be outside Somalia."],
      ["How long we keep it", "Your account and stores: until you delete them. After you ask, you have 14 days to change your mind. You can also delete a store at once. Safety copies are gone 14 days later. Details of shoppers: 30 days after a test order, or after a real order has ended, and 180 days at most if it never ends. Reports: one year after we decided."],
      ["Your rights", "You can see, correct, download, and delete your data yourself, under \"Your account\", free of charge. For anything else, write to {email}. You can also complain to the Data Protection Authority of Somalia."],
      ["If something goes wrong", "If data is lost or seen by somebody else and that is a risk for you, we tell the authority within 72 hours, and you without delay."],
      ["Age", "Only adults, from 18 years on, may have an account."],
      ["Decisions by computers", "The AI makes suggestions. You decide about each of them. No computer decides about your account."],
    ],
  },
  so: {
    title: "Asturnaanta",
    parts: [
      ["Cidda mas'uulka ka ah", "{name}, {country}, ayaa maamula Store Builder. Waxaad u qori kartaa {email}."],
      ["Waxa aan ka ururino milkiilayaasha dukaamada", "Ciwaanka iimaylkaaga, furahaaga sirta ah oo qaab aan cidna akhrin karin ah, luqaddaada, iyo goorta aad oggolaatay shuruudahayaga. Wax kasta oo aad u qorto ama u soo geliso dukaamadaada: sharaxaado, summado, alaabo, sawirro, iyo codsiyo isbeddel. Sawirradaada iyo astaantaada, intaanan kaydin, waxaan ka saarnaa wax kasta oo faylka ku qarsoon, sida goobta iyo waqtiga. Waxaan sidoo kale haynaa maalinta aad sheegtay inaad isticmaali karto. Magaca, iimaylka, iyo telefoonka aad u bixiso bogga xiriirka ee dukaanka. Kuwaas dadweynaha ayaa arka. Dhowr eray oo ku saabsan qalabka aad ku soo gasho, sida “Chrome on Android”, iyo maalintii u dambaysay ee la isticmaalay, si aad u aragto meelaha aad ku jirto. Haddii aad isticmaasho tallaabada labaad: calaamadaha koodhadhkaaga dheeraadka ah. Haddii aad caawiyayaal casuunto, waxaan haynaa ciwaanka iimaylkooda iyo waxa ay samayn karaan. Inta ay alaabtaadu kugu kacdo, iyo waxa aad nooga sheegto rarka iyo canshuurta kastamka. Adiga oo keliya ayaa arka lambarradan. Maalin kasta waxaan tirinaa inta qof ee dukaankaaga timid. Ma haynno cidda ay ahaayeen. Haddii aad codsato awood dheeraad ah ama server kuu gaar ah: waxa aad codsatay, iyo lambarka lacag bixintaada. Haddii wax dukaankaaga ku jira ay ka hor iman karaan xeerarkayaga: qaybtaas qoraalkaaga, waxa aad nooga sheegto, iyo go'aankayaga."],
      ["Waxa aan ka ururino macaamiisha", "Dalabka tijaabada ah: magaca iyo iimaylka. Dalabka dhabta ah: magaca, telefoonka, cinwaanka, iimaylka haddii la bixiyo, sida lacagta loo bixiyo, iyo lambarka lacag bixinta. Weligeed ma aha lambarka kaarka, PIN, ama koodh. Dhammaan waxaa loogu talagalay milkiilaha dukaanka. Milkiilaha ayaa mas'uul ka ah, annaguna waan u haynaa. Haddii shirkad rabto magaceeda iyo lambarkeeda canshuurta inay rasiidhka ku yaallaan, halkaas ayay ku sii jirayaan inta dukaanku hayo rasiidhadiisa. Magac qof gaar ah kuma yaal rasiidhna. Haddii qiimo dhimis hal mar keliya u shaqayso lambar kasta, waxaan haynaa calaamad lambarka laga sameeyay ilaa 30 maalmood ka dib qiimo dhimista. Haddii qof dukaan ka warbixiyo, waxaan haynaa waxa uu qoro. Haddii dukaan leeyahay warside, oo aad calaamadiso sanduuq madhan oo aad iimayl ku xaqiijiso, ciwaankaaga waan u haynaa ilaa aad hal riixid ku joojiso."],
      ["Waxa aan ka ururino qof kasta", "Ciwaankaaga internetka, muddo gaaban, si loo joojiyo weerarrada. Cookies ku haya inaad ku jirto oo xasuusta luqaddaada iyo midabbada. Kuma raacno, xayeysiis ma tusno, waxbana ma iibinno."],
      ["Sababta, iyo saldhigga sharciga", "Si aan kuu siinno adeegga aad isku qortay (heshiis). Si aan u ilaalino (waajibkayaga ilaalinta xogta). Wax kasta oo kale marka hore waan ku weydiin lahayn."],
      ["Cidda hesha xogta", "Server-yadayada: Hostinger. Qoraallada summaddaada iyo alaabtaada: DeepInfra, oo aan haynin, waxna ka baran. Sawirrada: Cloudflare. Haddii aad haa tiraahdo oo keliya: Cloudflare waxay sidoo kale heshaa nuqullo yaryar oo sawirradaada ah, si ay magacyo ugu soo jeediso. Raadinta alaabta: API.SH, oo weydiisa Alibaba. Sarrifka lacagaha wuxuu ka yimaadaa ExchangeRate-API, kaas oo aan waxba kaa ogaan. Iimaylada: Lettr, oo ku gudbisa SparkPost. Ma raacno inaad iimaylka furtay iyo in kale. Waxay helaan oo keliya waxa ay u baahan yihiin, furahaaga sirta ahna marna ma helaan."],
      ["Waddamada", "Server-kayaga: [waddanka server-ka]. DeepInfra: Mareykanka. Lettr: Midowga Yurub. Cloudflare waxay ka shaqaysaa waddamo badan. SparkPost iyo API.SH waddan nooma sheegaan. Markaa xogtaadu waxay sidoo kale ku jiri kartaa meel ka baxsan Soomaaliya."],
      ["Muddada aan hayno", "Akoonkaaga iyo dukaamadaada: ilaa aad tirtirto. Markaad codsato kaddib, waxaad haysataa 14 maalmood oo aad kaga noqon karto. Dukaan isla markiiba waad tirtiri kartaa. Nuqullada badbaadada waxaa la tirtiraa 14 maalmood kaddib. Xogta macaamiisha: 30 maalmood dalab tijaabo ah kaddib, ama marka dalab dhab ahi dhammaado kaddib, ugu badnaan 180 maalmood haddii uusan dhammaan. Warbixinnada: hal sano go'aankeenna kaddib."],
      ["Xuquuqdaada", "Xogtaada adiga ayaa arki kara, sixi kara, soo dejisan kara, oo tirtiri kara, bogga \"Akoonkaaga\", lacag la'aan. Wax kale, u qor {email}. Waxaad sidoo kale u cabban kartaa Hay'adda Ilaalinta Xogta Soomaaliya."],
      ["Haddii wax khaldamaan", "Haddii xog lunto ama qof kale arko oo ay khatar kugu tahay, waxaan hay'adda ku wargelinaynaa 72 saacadood gudahood, adigana dib u dhac la'aan."],
      ["Da'da", "Dadka waaweyn oo keliya, 18 sano iyo ka badan, ayaa akoon yeelan kara."],
      ["Go'aannada kombiyuutarka", "AI-gu wuxuu bixiyaa talooyin. Adiga ayaa mid kasta go'aan ka gaara. Kombiyuutar kama gaaro go'aan akoonkaaga."],
    ],
  },
};

export const terms: Both = {
  en: {
    title: "Terms",
    parts: [
      ["Between whom", "These terms are between you and {name}, {country}, who runs Store Builder."],
      ["What you get", "Tools to design an online store with the help of an AI, and an address where others can see it. **Every order is only a test until we allow real orders for your store.** Do not count on income from it. People who bought something can review it. You can answer and report reviews, but not remove them, and we decide about reports."],
      ["Who may join", "You are 18 or older, your details are true, and you keep your password to yourself."],
      ["Your store is yours", "Your texts, pictures, and products stay yours. We may show and store them only to run your store. You are responsible for what your store says and shows."],
      ["What is forbidden", "Fraud, stolen or copied goods and brands, weapons, drugs, medicine on prescription, false documents and money, protected animals, adult content, gambling, promises of quick money, alcohol, tobacco, hate, and everything else that is against the law."],
      ["Pictures and texts of others", "Use only what you may use. That is also true for photos that suppliers offer."],
      ["The AI can be wrong", "Read everything before you approve it, also prices and descriptions. We do not promise that a suggestion is right, or that nobody else gets a similar one."],
      ["Who is behind your store", "Your store shows your name and a way to reach you. Every sale is only between you and the shopper."],
      ["Real orders", "Shoppers pay you directly. We never receive, hold, or send their money, and we take no part in the sale. You confirm a payment only after you saw it yourself, deliver what was paid, and send money back when you cancel. We can stop real orders in your store, and we say why. You set the rules for returns in your store, and shoppers see them before they order. If something is broken, wrong, or never arrives, you replace it or send the money back. We never pay for it."],
      ["Plans and credits", "AI work and publishing need a paid plan. A plan brings credits each month, and unused ones end with that month. Extra credits last 12 months, and wait while no plan runs. AI work takes the price that was on the button, and gives it back if it fails because of us. Credits are no money: they cannot be paid out or given to others. Prices can rise, and you read it 7 days before. We give no money back for plans or credits, as far as the law allows that, also if you stop early."],
      ["If somebody reports your store", "A person looks at it. We can take a store offline or block an account, and we say why. You can object by writing to {email}. Even then you can download your data."],
      ["If something does not work", "We try to keep everything running and make copies every night, but we cannot promise that it never fails. As far as the law allows, we pay nothing for what you lose through that, such as sales, orders, or data. This is not true for harm that we cause on purpose."],
      ["Leaving", "You can delete a store or your account at any time. If we end Store Builder, we tell you at least 30 days before. You can download your data until then, and unused time and credits end without money back, as far as the law allows that."],
      ["Changes, and which law applies", "If these terms change, we show you what is new and ask you again. If we disagree, we first write to each other and try to solve it. Otherwise, the law of Somalia applies, and the courts in Mogadishu decide."],
    ],
  },
  so: {
    title: "Shuruudaha",
    parts: [
      ["Labada dhinac", "Shuruudahani waxay u dhexeeyaan adiga iyo {name}, {country}, oo maamula Store Builder."],
      ["Waxa aad hesho", "Qalab aad ku naqshadayso dukaan online ah adigoo AI kaa caawinayo, iyo ciwaan dadka kale ka arki karaan. **Dalab kastaa waa tijaabo keliya ilaa aan dukaankaaga u oggolaanno dalabyo dhab ah.** Ha ku xisaabtamin dakhli."],
      ["Cidda ku biiri karta", "Waxaad tahay 18 sano ama ka badan, faahfaahintaadu waa run, furahaaga sirta ahna cidna ma siinaysid."],
      ["Dukaankaagu waa kaaga", "Qoraalladaada, sawirradaada, iyo alaabtaadu adiga ayay kuu sii ahaanayaan. Waxaan u muujin karnaa oo u kaydin karnaa oo keliya si dukaankaagu u shaqeeyo. Adiga ayaa mas'uul ka ah waxa dukaankaagu sheego oo muujiyo."],
      ["Waxa mamnuuca ah", "Khiyaano, alaab ama astaamo la xaday ama la koobiyeeyay, hub, daroogo, daawooyinka dhakhtarka, dukumentiyo iyo lacag been abuur ah, xayawaanka la ilaaliyo, waxyaabo dadka waaweyn, khamaar, ballanqaad lacag degdeg ah, khamri, tubaako, nacayb, iyo wax kasta oo sharciga ka soo horjeeda."],
      ["Sawirrada iyo qoraallada dadka kale", "Isticmaal oo keliya waxa laguu oggol yahay. Taasi waxay khusaysaa sidoo kale sawirrada ay bixiyaan alaab-qeybiyeyaashu."],
      ["AI-gu wuu khaldami karaa", "Akhri wax kasta ka hor intaadan oggolaan, xitaa qiimaha iyo sharaxaadda. Ma ballan qaadayno in taladu sax tahay, ama in qof kale aanu helin mid la mid ah."],
      ["Cidda leh dukaankaaga", "Dukaankaagu wuxuu muujiyaa magacaaga iyo hab lagula soo xiriiro. Iib kastaa wuxuu u dhexeeyaa adiga iyo macmiilka oo keliya."],
      ["Dalabyada dhabta ah", "Macaamiishu lacagta si toos ah ayay kuu siinayaan. Annagu weligeen lacagtooda ma helno, ma haynno, mana dirno, iibkana kuma jirno. Lacag bixinta xaqiiji oo keliya markaad adigu aragto, gaarsii waxa la bixiyay, lacagtana celi markaad dalab joojiso. Dalabyada dhabta ah dukaankaaga waan ka joojin karnaa, sababtana waan kuu sheegaynaa. Xeerarka celinta ee dukaankaaga adiga ayaa dejiya, macaamiishuna way arkaan ka hor intaanay dalban. Haddii wax jabaan, khaldan yihiin, ama aanay weligood iman, waad beddeshaa ama lacagta ayaad celisaa. Annagu weligeen ma bixinno."],
      ["Qorshayaasha iyo dhibcaha", "Shaqada AI iyo daabacaaddu waxay u baahan yihiin qorshe la bixiyay. Qorshuhu bil kasta wuxuu keenaa dhibco, kuwa aan la isticmaalinna waxay la dhammaadaan bishaas. Dhibcaha dheeraadka ah waxay soconayaan 12 bilood, wayna sugayaan marka qorshe aanu socon. Shaqada AI waxay qaadataa qiimihii badhanka ku qornaa, wayna soo celisaa haddii ay annaga awgeen u fashilanto. Dhibcuhu lacag ma aha: lama bixin karo, cid kalena lama siin karo. Qiimuhu wuu kordhi karaa, waadna akhrinaysaa 7 maalmood ka hor. Lacag uma celinno qorshayaasha iyo dhibcaha, inta sharcigu oggol yahay, xitaa haddii aad goor hore joojiso."],
      ["Haddii qof ka warbixiyo dukaankaaga", "Qof ayaa eegaya. Waan xiri karnaa dukaan ama waan joojin karnaa akoon, sababtana waan sheegnaa. Waad diidi kartaa adigoo u qoraya {email}. Xitaa markaas waad soo dejisan kartaa xogtaada."],
      ["Haddii wax aanay shaqayn", "Waxaan isku dayeynaa in wax walba shaqeeyaan, habeen kastana nuqul ayaan samaynaa, laakiin ma ballan qaadi karno inaanay marna fashilmin. Inta sharcigu oggol yahay, waxba kama bixinno waxa aad sidaas ku weydo, sida iib, dalabyo, ama xog. Taasi ma khusayso dhibaato aan ula kac u geysanno."],
      ["Ka bixidda", "Dukaan ama akoonkaaga waad tirtiri kartaa goor kasta. Haddii aan joojinno Store Builder, waxaan kuu sheegaynaa ugu yaraan 30 maalmood ka hor. Ilaa markaas xogtaada waad soo dejisan kartaa. Waqtiga iyo dhibcaha aan la isticmaalin waxay dhammaadaan lacag celin la'aan, inta sharcigu oggol yahay."],
      ["Isbeddellada, iyo sharciga khuseeya", "Haddii shuruudahani isbeddelaan, waxaan ku tusinaynaa waxa cusub, mar kalena waan ku weydiinaynaa. Haddii aan isku khilaafno, marka hore waan isu qoraynaa oo waxaan isku dayeynaa inaan xallino. Haddii kale, sharciga Soomaaliya ayaa khuseeya, maxkamadaha Muqdisho ayaana go'aaminaya."],
    ],
  },
};
