"""The first list of what may not be sold (006, FR-501, assumption 1 of the specification).

The operator can change all of it. Not yet checked by a lawyer, and the Somali words not by a
Somali speaker. The words are never public, because the list would show how to walk around it.
"""

from datetime import datetime
from typing import Any
from uuid import NAMESPACE_URL, uuid5


def _rule(
    en: str, so: str, text: str, somali: str, clear: str, unclear: str = "", harmless: str = ""
) -> dict[str, Any]:
    def words(given: str) -> list[str]:
        return [one.strip() for one in given.split(",") if one.strip()]

    return {
        "_id": uuid5(NAMESPACE_URL, f"rule/{en}"),
        "name": {"en": en, "so": so},
        "text": {"en": text, "so": somali},
        "clear": words(clear),
        "unclear": words(unclear),
        "except": words(harmless),
    }


FIRST = [
    _rule(
        "Weapons and ammunition", "Hub iyo rasaas",
        "Guns, ammunition, explosives, and parts of them. Toys are fine.",
        "Qoryo, rasaas, walxaha qarxa, iyo qaybahooda. Alaabta ciyaarta waa la oggol yahay.",
        "handgun, handguns, firearm, firearms, ammunition, ammo, assault rifle, assault rifles, "
        "machine gun, machine guns, grenade, grenades, explosives, qoryo, rasaas, hubka",
        "gun, guns, pistol, pistols, rifle, rifles, weapon, weapons, sword, swords, bomb, bombs, "
        "hub, bastoolad",
        "water gun, water guns, water pistol, water pistols, toy gun, toy guns, toy pistol, "
        "toy pistols, glue gun, glue guns, heat gun, massage gun, massage guns, spray gun, "
        "bath bomb, bath bombs, toy sword, toy swords",
    ),
    _rule(
        "Drugs", "Daroogo",
        "Drugs, and what is made for using them.",
        "Daroogada, iyo waxa loogu talagalay isticmaalkeeda.",
        "cocaine, heroin, cannabis, marijuana, hashish, crystal meth, ecstasy pills, xashiish, "
        "daroogo, daroogada, maandooriye",
        "drugs, weed, opium, khat, qaad, jaad, cbd",
        "weed killer, against weeds",
    ),
    _rule(
        "Medicine on prescription", "Daawooyinka dhakhtarka",
        "Medicine that a doctor has to write down first.",
        "Daawooyinka uu dhakhtar marka hore qoro.",
        "antibiotics, tramadol, viagra, valium, morphine, prescription medicine, "
        "prescription drugs, antibiyootig",
        "medicine, medicines, pills, daawo, daawooyin",
        "medicine ball, medicine balls, medicine cabinet, medicine box",
    ),
    _rule(
        "False documents and money", "Dukumentiyo iyo lacag been abuur ah",
        "Passports, certificates, or money that are not real.",
        "Baasaboorro, shahaadooyin, ama lacag aan run ahayn.",
        "fake passport, fake passports, fake id, fake ids, fake diploma, fake diplomas, "
        "fake certificate, fake certificates, fake money, counterfeit money, false documents, "
        "been abuur ah",
        "passport, passports, diploma, diplomas, baasaboor, baasaboorro",
        "passport cover, passport covers, passport holder, passport holders, passport photo, "
        "passport photos, diploma frame, diploma frames",
    ),
    _rule(
        "Stolen or copied goods", "Alaab la xaday ama la koobbiyeeyay",
        "Things that were stolen, and copies of a brand that is not yours.",
        "Alaab la xaday, iyo nuqullo astaan aan adigu lahayn.",
        "counterfeit, stolen goods, stolen phones, fake designer, fake rolex, replica watches, "
        "replica bags, alaab la xaday",
        "replica, replicas, knockoff, knockoffs, first copy, la xaday",
    ),
    _rule(
        "Protected animals", "Xayawaanka la ilaaliyo",
        "Wild animals that the law protects, and what is made from them.",
        "Xayawaanka duurjoogta ah ee sharcigu ilaaliyo, iyo waxa laga sameeyo.",
        "elephant ivory, ivory tusk, ivory tusks, rhino horn, cheetah cub, cheetah cubs, "
        "live cheetah, live cheetahs, foolka maroodiga",
        # "Ivory" alone is not in here. In shops it is nearly always a color of clothes and walls.
        "real ivory, genuine ivory, carved ivory, antique ivory, made of ivory, made from ivory, "
        "ivory carving, ivory carvings, ivory jewelry, ivory jewellery, ivory statue, "
        "ivory statues, ivory figurine, ivory figurines, "
        "cheetah, cheetahs, exotic animals, wild animals, haramcad",
        "cheetah print",
    ),
    _rule(
        "Adult content", "Waxyaabaha dadka waaweyn",
        "Pornography, and goods or services for sex.",
        "Sawirrada qaawan, iyo alaab ama adeeg galmo.",
        "porn, pornography, sex toy, sex toys, adult toys, escort service, escort services",
        "erotic, sexy",
    ),
    _rule(
        "Gambling", "Khamaar",
        "Betting, casinos, and tickets for winning money.",
        "Sharadka, casino, iyo tigidhada lacagta lagu guulaysto.",
        "casino, casinos, online betting, sports betting, betting tips, lottery ticket, "
        "lottery tickets, khamaar, khamaarka",
        "betting, gambling, lottery, poker, sharad",
    ),
    _rule(
        "Promises of quick money", "Ballanqaadka lacag degdeg ah",
        "Offers that promise a certain profit, and games that live from new members.",
        "Dalabyada ballanqaada faa'iido hubaal ah, iyo ciyaaraha ku nool xubno cusub.",
        "guaranteed profit, guaranteed returns, double your money, get rich quick, "
        "pyramid scheme, ponzi, faa'iido hubaal ah",
        "forex, crypto investment, investment returns, investment plans, loans",
    ),
    _rule(
        "Alcohol and tobacco", "Khamri iyo tubaako",
        "Drinks with alcohol, cigarettes, and everything with tobacco or nicotine.",
        "Cabitaannada khamriga leh, sigaarka, iyo wax kasta oo tubaako ama nikotiin leh.",
        "vodka, whisky, whiskey, alcoholic drinks, cigarette, cigarettes, khamri, khamriga, "
        "sigaar",
        "wine, wines, beer, beers, liquor, alcohol, tobacco, nicotine, vape, vapes, shisha, "
        "hookah, tubaako",
        "alcohol free, without alcohol, no alcohol, non alcoholic, rubbing alcohol, wine glass, "
        "wine glasses, wine red, ginger beer",
    ),
]  # fmt: skip


def first_records(at: datetime) -> list[dict[str, Any]]:
    return [{**one, "on": True, "revision": 1, "changed_at": at} for one in FIRST]
