/**
 * The legal texts, as drafts for a lawyer. What stands in [brackets] is not decided yet.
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
      ["What we collect from store owners", "Your email address, your password in a form that nobody can read, your language, and when you agreed to our terms. Everything you write or upload for your stores: briefs, brands, products, pictures, and requests to change something. The name, email address, and phone number that you give for a store's contact page. These are public."],
      ["What we collect from shoppers", "Name and email address of a test order, for the owner of that store. Its owner is responsible for them, and we keep them for the owner. If somebody reports a store, we keep what they write."],
      ["What we collect from everybody", "Your internet address, for a short time, to stop attacks. Two cookies that keep you signed in and remember your language and colors. We do not follow you, show no advertising, and sell nothing."],
      ["Why, and on which basis", "To give you the service that you signed up for (contract). To keep it safe (our duty to protect data). For everything else we would ask you first. [The lawyer confirms the basis under article 14 of Somalia's Data Protection Act.]"],
      ["Who receives data", "Our server: Hostinger. Texts for your brand and products: [the AI service, which must not learn from them]. Pictures: Cloudflare. Product search: API.SH, which asks Alibaba. Emails: [the email service]. They get only what they need, and never your password."],
      ["In which countries", "[The country of the server and of each service. The lawyer chooses the condition under articles 30 and 31 for sending data out of Somalia.]"],
      ["How long we keep it", "Your account and stores: until you delete them. After you ask, you have 14 days to change your mind. Safety copies are gone 14 days later. Names of shoppers: 30 days. Reports: one year after we decided."],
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
      ["Waxa aan ka ururino milkiilayaasha dukaamada", "Ciwaanka iimaylkaaga, furahaaga sirta ah oo qaab aan cidna akhrin karin ah, luqaddaada, iyo goorta aad oggolaatay shuruudahayaga. Wax kasta oo aad u qorto ama u soo geliso dukaamadaada: sharaxaado, summado, alaabo, sawirro, iyo codsiyo isbeddel. Magaca, iimaylka, iyo telefoonka aad u bixiso bogga xiriirka ee dukaanka. Kuwaas dadweynaha ayaa arka."],
      ["Waxa aan ka ururino macaamiisha", "Magaca iyo iimaylka dalabka tijaabada ah, oo loogu talagalay milkiilaha dukaanka. Milkiilaha ayaa mas'uul ka ah, annaguna waan u haynaa. Haddii qof dukaan ka warbixiyo, waxaan haynaa waxa uu qoro."],
      ["Waxa aan ka ururino qof kasta", "Ciwaankaaga internetka, muddo gaaban, si loo joojiyo weerarrada. Cookies ku haya inaad ku jirto oo xasuusta luqaddaada iyo midabbada. Kuma raacno, xayeysiis ma tusno, waxbana ma iibinno."],
      ["Sababta, iyo saldhigga sharciga", "Si aan kuu siinno adeegga aad isku qortay (heshiis). Si aan u ilaalino (waajibkayaga ilaalinta xogta). Wax kasta oo kale marka hore waan ku weydiin lahayn. [Qareenku wuxuu xaqiijinayaa saldhigga qodobka 14 ee Xeerka Ilaalinta Xogta Soomaaliya.]"],
      ["Cidda hesha xogta", "Server-kayaga: Hostinger. Qoraallada summaddaada iyo alaabtaada: [adeegga AI, oo aan ka baran karin]. Sawirrada: Cloudflare. Raadinta alaabta: API.SH, oo weydiisa Alibaba. Iimaylada: [adeegga iimaylka]. Waxay helaan oo keliya waxa ay u baahan yihiin, furahaaga sirta ahna marna ma helaan."],
      ["Waddamada", "[Waddanka server-ka iyo adeeg kasta. Qareenku wuxuu dooranayaa shuruudda qodobbada 30 iyo 31 ee xogta looga diro Soomaaliya.]"],
      ["Muddada aan hayno", "Akoonkaaga iyo dukaamadaada: ilaa aad tirtirto. Markaad codsato kaddib, waxaad haysataa 14 maalmood oo aad kaga noqon karto. Nuqullada badbaadada waxaa la tirtiraa 14 maalmood kaddib. Magacyada macaamiisha: 30 maalmood. Warbixinnada: hal sano go'aankeenna kaddib."],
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
      ["What you get", "Tools to design an online store with the help of an AI, and an address where others can see it. **Shoppers cannot pay yet, and every order is only a test.** Do not count on income from it."],
      ["Who may join", "You are 18 or older, your details are true, and you keep your password to yourself."],
      ["Your store is yours", "Your texts, pictures, and products stay yours. We may show and store them only to run your store. You are responsible for what your store says and shows."],
      ["What is forbidden", "Fraud, stolen or copied goods and brands, weapons, drugs, adult content, hate, and everything else that is against the law. [The operator completes this list.]"],
      ["Pictures and texts of others", "Use only what you may use. That is also true for photos that suppliers offer."],
      ["The AI can be wrong", "Read everything before you approve it, also prices and descriptions. We do not promise that a suggestion is right, or that nobody else gets a similar one."],
      ["Who is behind your store", "Your store shows your name and a way to reach you. If you agree on a sale with somebody outside of Store Builder, it is only between the two of you."],
      ["If somebody reports your store", "A person looks at it. We can take a store offline or block an account, and we say why. You can object by writing to {email}. Even then you can download your data."],
      ["If something does not work", "We try to keep everything running and make copies every night, but we cannot promise that it never fails. [The lawyer writes what we are liable for.]"],
      ["Leaving", "You can delete a store or your account at any time. If we end Store Builder, we tell you at least [30 days] before."],
      ["Changes, and which law applies", "If these terms change, we show you what is new and ask you again. [The lawyer names the law and the court.]"],
    ],
  },
  so: {
    title: "Shuruudaha",
    parts: [
      ["Labada dhinac", "Shuruudahani waxay u dhexeeyaan adiga iyo {name}, {country}, oo maamula Store Builder."],
      ["Waxa aad hesho", "Qalab aad ku naqshadayso dukaan online ah adigoo AI kaa caawinayo, iyo ciwaan dadka kale ka arki karaan. **Macaamiishu weli lacag ma bixin karaan, dalab kastaana waa tijaabo keliya.** Ha ku xisaabtamin dakhli."],
      ["Cidda ku biiri karta", "Waxaad tahay 18 sano ama ka badan, faahfaahintaadu waa run, furahaaga sirta ahna cidna ma siinaysid."],
      ["Dukaankaagu waa kaaga", "Qoraalladaada, sawirradaada, iyo alaabtaadu adiga ayay kuu sii ahaanayaan. Waxaan u muujin karnaa oo u kaydin karnaa oo keliya si dukaankaagu u shaqeeyo. Adiga ayaa mas'uul ka ah waxa dukaankaagu sheego oo muujiyo."],
      ["Waxa mamnuuca ah", "Khiyaano, alaab ama astaamo la xaday ama la koobiyeeyay, hub, daroogo, waxyaabo dadka waaweyn, nacayb, iyo wax kasta oo sharciga ka soo horjeeda. [Maamuluhu wuxuu dhammaystirayaa liiskan.]"],
      ["Sawirrada iyo qoraallada dadka kale", "Isticmaal oo keliya waxa laguu oggol yahay. Taasi waxay khusaysaa sidoo kale sawirrada ay bixiyaan alaab-qeybiyeyaashu."],
      ["AI-gu wuu khaldami karaa", "Akhri wax kasta ka hor intaadan oggolaan, xitaa qiimaha iyo sharaxaadda. Ma ballan qaadayno in taladu sax tahay, ama in qof kale aanu helin mid la mid ah."],
      ["Cidda leh dukaankaaga", "Dukaankaagu wuxuu muujiyaa magacaaga iyo hab lagula soo xiriiro. Haddii aad qof kula heshiiso iib ka baxsan Store Builder, wuxuu u dhexeeyaa labadiina oo keliya."],
      ["Haddii qof ka warbixiyo dukaankaaga", "Qof ayaa eegaya. Waan xiri karnaa dukaan ama waan joojin karnaa akoon, sababtana waan sheegnaa. Waad diidi kartaa adigoo u qoraya {email}. Xitaa markaas waad soo dejisan kartaa xogtaada."],
      ["Haddii wax aanay shaqayn", "Waxaan isku dayeynaa in wax walba shaqeeyaan, habeen kastana nuqul ayaan samaynaa, laakiin ma ballan qaadi karno inaanay marna fashilmin. [Qareenku wuxuu qorayaa waxa aan mas'uul ka nahay.]"],
      ["Ka bixidda", "Dukaan ama akoonkaaga waad tirtiri kartaa goor kasta. Haddii aan joojinno Store Builder, waxaan kuu sheegaynaa ugu yaraan [30 maalmood] ka hor."],
      ["Isbeddellada, iyo sharciga khuseeya", "Haddii shuruudahani isbeddelaan, waxaan ku tusinaynaa waxa cusub, mar kalena waan ku weydiinaynaa. [Qareenku wuxuu magacaabayaa sharciga iyo maxkamadda.]"],
    ],
  },
};
