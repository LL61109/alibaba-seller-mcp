"""Configuration for the single-store photo and draft build."""
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Config:
    state_dir: Path
    allowed_paths: tuple[Path, ...] = ()
    app_key: str = ""
    app_secret: str = ""
    redirect_uri: str = ""
    # New unified platform (open.alibaba.com console). Gateway and authorize host
    # are both open-api.alibaba.com per the seller-authorization docs.
    gateway: str = "https://open-api.alibaba.com/rest"
    # Legacy TOP gateway (used by some ICBU APIs, e.g. photobank.upload). Different
    # signing (no api-name prefix) and token param name (`session`).
    sync_gateway: str = "https://open-api.alibaba.com/sync"
    authorize_url: str = "https://open-api.alibaba.com/oauth/authorize"
    # force_auth=true forces the login/consent screen each time.
    auth_force_auth: str = "true"
    sign_method: str = "sha256"

    # Schema-based publish flow (Global B2B).
    method_schema_get: str = "alibaba.icbu.product.schema.get"
    method_schema_add: str = "alibaba.icbu.product.schema.add"
    method_schema_add_draft: str = "alibaba.icbu.product.schema.add.draft"
    method_schema_render: str = "alibaba.icbu.product.schema.render"
    method_schema_render_draft: str = "alibaba.icbu.product.schema.render.draft"
    method_schema_update: str = "alibaba.icbu.product.schema.update"
    method_product_update: str = "alibaba.icbu.product.update"
    method_photo_upload: str = "alibaba.icbu.photobank.upload"
    # Category system attributes (for required icbuCatProp fields).
    method_category_attribute_get: str = "alibaba.icbu.category.attribute.get"
    method_category_level_attr_get: str = "alibaba.icbu.category.level.attr.get"
    # Product groups.
    method_product_group_get: str = "alibaba.icbu.product.group.get"
    method_product_group_add: str = "alibaba.icbu.product.group.add"
    # Relation APIs take ENCRYPTED product/video ids; encrypt numeric ids with these.
    method_product_id_encrypt: str = "alibaba.icbu.product.id.encrypt"
    method_product_id_decrypt: str = "alibaba.icbu.product.id.decrypt"
    # Video ↔ product relation.
    method_video_relate_main: str = "alibaba.icbu.video.relation.product.main"
    method_video_relate_detail: str = "alibaba.icbu.video.relation.product.detail"
    method_video_relation_list: str = "alibaba.icbu.video.relation.product.list"
    method_video_query: str = "alibaba.icbu.video.query"
    # productDescType option code. 2=普通编辑; the console's 智能编辑 (AI structured
    # detail) mode uses 4 (confirmed from the backend publish payload), which is why
    # it is the default here for AI-generated structured details.
    product_desc_type_default: str = "4"

    @property
    def token_store_path(self) -> Path:
        return self.state_dir / "tokens.json"

    def require_alibaba(self) -> None:
        if not self.app_key or not self.app_secret:
            raise RuntimeError("请在本机运行「授权店铺」（Windows 用 .bat，Mac 用 .command）后重新连接。")
