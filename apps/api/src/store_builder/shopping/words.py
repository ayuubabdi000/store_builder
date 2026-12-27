"""The words of the shopper's pages, in both languages (FR-410, FR-430).

The Somali ones are only shown once a Somali speaker has approved them.
"""

from typing import Any

from store_builder.core.database import Language

WORDS: dict[Language, dict[str, Any]] = {
    "en": {
        "back": "Back to the store",
        "info": "Delivery, paying, and returns",
        "delivery": "Delivery",
        "free": "Free",
        "collect": "Collect it yourself",
        "pay": "How you pay",
        "cash": "Cash on delivery",
        "highest": "up to {price}",
        "directly": "You pay the owner of this store directly, and not Store Builder.",
        "secret": "Never send anybody your PIN, password, or a code.",
        "returns": "Returns",
        "days": "You can return something within {days} days after you got it.",
        "no_days": "This store takes nothing back that you simply do not want any more.",
        "wrong": "You can always report what is damaged, wrong, or missing.",
        "contact": "Contact the owner",
        "ask": "Ask about this product",
    },
    "so": {
        "back": "Ku noqo dukaanka",
        "info": "Gaarsiinta, lacag bixinta, iyo celinta",
        "delivery": "Gaarsiinta",
        "free": "Bilaash",
        "collect": "Adigu soo qaado",
        "pay": "Sida aad u bixiso lacagta",
        "cash": "Lacag caddaan ah marka la keeno",
        "highest": "ilaa {price}",
        "directly": "Lacagta waxaad si toos ah u siinaysaa milkiilaha dukaankan, ee ma siinaysid "
        "Store Builder.",
        "secret": "Weligaa ha u dirin qofna PIN-kaaga, furahaaga sirta ah, ama koodh.",
        "returns": "Celinta",
        "days": "Alaabta waad celin kartaa {days} maalmood gudahood marka aad hesho kaddib.",
        "no_days": "Dukaankani dib uma qaato alaab aad iska doonaynin keliya.",
        "wrong": "Mar walba waad soo sheegi kartaa wixii jaban, khaldan, ama maqan.",
        "contact": "La xiriir milkiilaha",
        "ask": "Wax ka weydii alaabtan",
    },
}
