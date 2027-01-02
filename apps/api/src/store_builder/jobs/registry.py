"""The kinds of job that exist. Each feature adds its own here."""

from store_builder.agents.edit_steps import EDIT_STORE
from store_builder.agents.graph import (
    CREATE_BRAND,
    CREATE_PRODUCTS,
    CREATE_SAMPLES,
    CREATE_STORE,
)
from store_builder.commerce.provisioning import BUILD_STORE, MAKE_OWN_STORE, UPDATE_STORE
from store_builder.deployments.service import PUBLISH_STORE
from store_builder.images.jobs import (
    CHANGE_IMAGE,
    CREATE_IMAGE,
    CREATE_MISSING_IMAGES,
    USE_SUPPLIER_PHOTO,
)
from store_builder.jobs.kinds import JobKind
from store_builder.marketplace.jobs import ADD_PRODUCT, SEARCH_PRODUCTS
from store_builder.own.suggesting import SUGGEST_FROM_PHOTOS

KINDS: dict[str, JobKind] = {
    "create_store": CREATE_STORE,
    "create_brand": CREATE_BRAND,
    "create_products": CREATE_PRODUCTS,
    "create_samples": CREATE_SAMPLES,
    "search_products": SEARCH_PRODUCTS,
    "add_product": ADD_PRODUCT,
    "create_image": CREATE_IMAGE,
    "create_missing_images": CREATE_MISSING_IMAGES,
    "change_image": CHANGE_IMAGE,
    "use_supplier_photo": USE_SUPPLIER_PHOTO,
    "build_store": BUILD_STORE,
    "update_store": UPDATE_STORE,
    "make_own_store": MAKE_OWN_STORE,
    "suggest_from_photos": SUGGEST_FROM_PHOTOS,
    "edit_store": EDIT_STORE,
    "publish_store": PUBLISH_STORE,
}
