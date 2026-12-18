#!/usr/bin/env python3
"""Check explicit Python import boundaries without importing application code."""

import ast
from importlib.util import resolve_name
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "src/backend/app"
DB_MODULES = (
    "app.infrastructure.database",
    "sqlalchemy",
    "sqlite3",
    "aiosqlite",
    "asyncpg",
    "psycopg",
    "psycopg2",
    "databases",
)
AUTH_DEPS = "app.http.dependencies.authentication"
REQUEST_MODEL = "app.routers.common.requests.RequestModel"
PATCH_SCHEMA = "app.routers.common.requests.patch_schema"
# These JSON documents are validated when loaded from storage as well as on input.
DOCUMENT_SCHEMAS = {
    "app.modules.community.common.domain.board_audit",
    "app.common.domain.community.board_layout_document",
    "app.common.domain.community.canvas_document",
}
COMMUNITY_RULES = {
    f"app.common.domain.community.{name}" for name in (
        "asset_limits", "board_fields", "board_policy", "board_layout_document", "board_layout_limits",
        "canvas_fields", "canvas_limits", "canvas_document", "interest", "tag", "values",
    )
}
SHARED_SCHEMAS = {
    "app.routers.common.requests", "app.routers.common.responses", "app.routers.common.types",
}
SCHEMA_BASES = {"pydantic.BaseModel", "pydantic.RootModel", "enum.Enum", "enum.StrEnum", "enum.IntEnum"}


def within(name: str, prefix: str) -> bool:
    return name == prefix or name.startswith(prefix + ".")


def imports(tree: ast.AST, module: str, package: bool):
    """Yield both the imported module/member and its local binding."""
    parent = module if package else module.rpartition(".")[0]
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                yield node, alias.name, alias.asname or alias.name.split(".")[0], True
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                base = resolve_name("." * node.level + base, parent)
            for alias in node.names:
                yield node, f"{base}.{alias.name}", alias.asname or alias.name, False


def qualified(node: ast.expr, bindings: dict[str, str]) -> str:
    if isinstance(node, ast.Subscript):
        return qualified(node.value, bindings)
    if isinstance(node, ast.Name):
        return bindings.get(node.id, node.id)
    if isinstance(node, ast.Attribute):
        return qualified(node.value, bindings) + "." + node.attr
    return ""


def annotated_base(value, bindings):
    """Return the underlying type of a scalar or list field with Pydantic metadata."""
    if not (
        isinstance(value, ast.Subscript) and qualified(value.value, bindings) == "typing.Annotated"
        and isinstance(value.slice, ast.Tuple) and len(value.slice.elts) >= 2
    ):
        return None
    base, *metadata = value.slice.elts
    if isinstance(base, ast.Subscript) and qualified(base.value, bindings) == "list":
        base = base.slice
    if not isinstance(base, (ast.Name, ast.Attribute)):
        return None
    if not all(
        isinstance(meta, ast.Call) and qualified(meta.func, bindings) in {
            "pydantic.Field", "pydantic.AfterValidator", "pydantic.BeforeValidator",
            "pydantic.PlainValidator", "pydantic.PlainSerializer", "pydantic.StringConstraints",
        } for meta in metadata
    ):
        return None
    return qualified(base, bindings)


# External ports available to each infrastructure adapter.
ADAPTER_IMPORTS = {
    "profile_photo": {
        "app.infrastructure.object_storage.base.ObjectStorage", "app.infrastructure.object_storage.base.StorageError",
        "app.infrastructure.object_storage.base.StorageErrorCode",
    },
    "notification": {
        "app.infrastructure.redis.interface.HashWriter",
        "app.infrastructure.mail.interface.MailMessage",
        "app.infrastructure.mail.interface.MailTransport",
        "app.infrastructure.celery.interface.TaskPublisher",
    },
}


# URL organization and use-case ownership are independent.
COMMUNITY_ROUTES = {
    **{name: name for name in ("board_media", "shelf", "asset", "tag", "interest")},
    **{f"board.{name}": "board" for name in (
        "subscription", "boards", "membership", "grades", "members", "layout",
    )},
    **{f"canvas.{name}": "canvas" for name in (
        "stats", "comments", "likes", "feed", "drafts", "documents", "publication", "lifecycle",
    )},
}
COMMUNITY_WORKFLOWS = set(COMMUNITY_ROUTES.values()) | {"community_cleanup"}
COMMUNITY_FEATURES = {
    "board": {"board", "board_grade", "board_membership", "board_layout", "board_subscription"},
    "canvas": {"canvas", "canvas_comment", "canvas_feed", "canvas_list", "canvas_like", "canvas_stats"},
    "community_cleanup": {"cleanup", "view_retention"},
}
RESPONSE_CONSTANTS = {
    "board": {"READ_ERRORS"},
    "canvas": {"READ_CODES", "WRITE_CODES", "READ_ERRORS"},
}
COMMUNITY_RESPONSES = {f"app.routers.v1.{group}.responses" for group in RESPONSE_CONSTANTS}
ROUTE_WORKFLOWS = {
    **COMMUNITY_ROUTES,
    "admin.demo": "admin",
    "admin.status": "admin",
    "api_keys": "developer_access",
    "auth.admin": "user_directory",
    "auth.login": "sign_in",
    "auth.me": "my_account",
    "auth.oauth": "oauth",
    "auth.recovery": "account_recovery",
    "auth.session": "session",
    "auth.signup": "registration",
    "billing.account": "billing_account",
    "billing.catalog": "billing_catalog",
    "billing.invoices": "billing_invoices",
    "billing.portal": "billing_portal",
    "billing.subscription": "billing_subscription",
    "billing.webhook": "billing_webhook",
    "events": "events",
    "inbox": "inbox",
    "inquiries": "inquiry",
}
V1 = "app.routers.v1."


WORKFLOW_IMPORTS = {
    "app.common.exceptions.operation_failure",
    "app.modules.user.account.exceptions.OAuthSignupFailed", "app.modules.user.account.exceptions.InvalidRegistration",
    "app.modules.api_key.exceptions.KeyCreationFailed",
    "app.modules.user.account.exceptions.AccountDeletionFailed", "app.modules.user.account.exceptions.DeletionCodeSendFailed",
    "app.modules.user.account.exceptions.PasswordChangeFailed", "app.modules.user.account.exceptions.PasswordCodeSendFailed",
}


GROUPS = {"community", "admin", "auth", "user", "notification", "billing"}


def module_depth(parts: list[str]) -> int:
    return 4 if len(parts) > 2 and parts[2] in GROUPS else 3


def modular_import_allowed(module: str, target: str) -> bool:
    if module in DOCUMENT_SCHEMAS and target in {
        "pydantic.BaseModel", "pydantic.BeforeValidator", "pydantic.ConfigDict",
        "pydantic.Field", "pydantic.field_validator", "pydantic.model_validator",
        "pydantic_core.PydanticSerializationError",
    }:
        return True
    if target == PATCH_SCHEMA:
        return module.removeprefix(V1) in {"board.boards", "board.grades", "board.members", "shelf"}
    if target == "app.routers.common.urls.oauth_callback_uri":
        return module == V1 + "auth.oauth"
    if within(target, "app.routers.common") and not any(within(target, group) for group in SHARED_SCHEMAS):
        return False
    if within(module, "app.modules.community"):
        # The image adapter offloads decoding. Neither request objects nor
        # HTTP renderers belong in any community module or its adapters.
        if any(within(target, name) for name in ("app.routers", "app.http", "fastapi", "starlette")):
            return (
                module == "app.modules.community.common.infrastructure.image"
                and target == "starlette.concurrency.run_in_threadpool"
            )
        if within(target, "pydantic"):
            return target == "pydantic.ValidationError" and module in {
                "app.modules.community.common.infrastructure.board_repository",
                "app.modules.community.common.infrastructure.canvas_repository",
            }
    if target == "app.common.logging.report_error" and not within(module, "app.infrastructure"):
        return module.startswith("app.modules.") and (
            module.endswith(".module") or ".infrastructure." in module
        ) and not module.endswith(".repository")
    if module.startswith(("app.routers.", "app.usecases.", "app.modules.")) and (
        within(target, "logging") or within(target, "app.common.logging")
    ):
        return False
    if target == "app.injection.transactional":
        return within(module, "app.usecases") and len(module.split(".")) == 4
    if within(target,"app.injection") and target != "app.injection.inject":
        return False
    if within(target, "app.deps"):
        return False
    if within(module, "app.http.dependencies") and within(target, "app.http.responses"):
        return (
            module == "app.http.dependencies.cookies"
            and target == "app.http.responses.cookies.refresh_cookie_names"
        )
    if within(module, "app.http.responses") and within(target, "app.http.dependencies"):
        return False
    if within(module, "app.http") and any(within(target, prefix) for prefix in (
        "app.routers", "app.main", "app.modules", "app.infrastructure", *DB_MODULES,
    )):
        return False
    if within(target, "app.http") and not (
        within(module, "app.http") or within(module, "app.routers") or module == "app.main"
    ):
        return False
    if within(module, "app.routers") and within(target, "app.modules"):
        return False
    if within(target, "stripe"):
        return within(module, "app.modules.billing.common.infrastructure.stripe")
    parts = module.split(".")
    dependency = target.split(".")
    depth = module_depth(parts)
    if within(module, "app.modules"):
        if len(parts) <= depth:
            return False
        if within(target, "app.modules"):
            # The parent groups related responsibilities but grants no sibling access.
            shared = (
                depth == 4 and dependency[:4] == [*parts[:3], "common"]
                and parts[3] not in {"inbox", "profile_photo"}
            )
            if dependency[:depth] != parts[:depth] and not shared:
                return False
            if len(dependency) < depth + 2:
                return False
    standard = dependency[0] in sys.stdlib_module_names and dependency[0] not in DB_MODULES
    if any(within(target, prefix) for prefix in ("app.services", "app.models", "app.bindings", "app.bootstrap", "app.utils", "app.core", "app.common.providers")):
        return False
    if within(target, "app.common.community"):
        return False
    if module == "app.common.community_errors":
        return standard
    if within(target, "app.common.domain.community") and not any(
        within(target, rule) for rule in COMMUNITY_RULES
    ):
        return False
    if within(module, "app.common.domain.community"):
        return standard or within(target, "app.common.domain")
    if within(target, "app.common.community_errors"):
        return target.endswith("ErrorCode") and (
            module in COMMUNITY_RESPONSES or module.removeprefix(V1) in COMMUNITY_ROUTES
            or within(module, "app.modules.community") or module == "app.http.dependencies.uploads"
        )
    if module == "app.http.dependencies.uploads" and within(target, "app.common.exceptions"):
        return target == "app.common.exceptions.DomainError"
    if within(module, "app.modules.community") and parts[depth:] == ["interface"]:
        # Shared value objects validate commands. Audit documents are only used by
        # membership and shared contracts, never by other features' interfaces.
        if within(target, "app.modules.community.common.domain.values"):
            return dependency[-1] in {"Revision", "AuditReason", "AuditedChange"}
        if within(target, "app.modules.community.common.domain.board_audit"):
            return parts[3] in {"common", "board_membership"} and dependency[-1].endswith(("State", "AuditChange"))
        if within(target, "app.modules.community.common.exceptions"):
            return parts[3] == "common" and dependency[-1].endswith("Exception")
    if within(target, "app.modules.community") and within(module, "app.usecases"):
        if len(parts) != 4 or len(dependency) != 6 or dependency[4] != "interface":
            return False
        feature, symbol = dependency[3], dependency[5]
        if parts[2] in {"my_account", "registration", "request_access", "sign_in", "startup"}:
            return feature == "account" and symbol == "CommunityAccountModule"
        return (
            parts[2] in COMMUNITY_WORKFLOWS and not symbol.startswith("_")
            and (feature == "common" or feature in COMMUNITY_FEATURES.get(parts[2], {parts[2]}))
        )
    if within(target, "app.common.domain.community"):
        return (
            within(module, "app.modules.community")
            or (within(module, "app.usecases") and len(parts) == 4 and parts[2] in COMMUNITY_WORKFLOWS)
            or module == "app.http.dependencies.uploads"
            or module in SHARED_SCHEMAS
            or module.removeprefix(V1) in COMMUNITY_ROUTES
        )
    if within(target, "app.common.domain.directory"):
        return (within(module, "app.modules") and parts[depth - 1] in {"directory", "identity", "demo"}) or (
            within(module, "app.usecases") and parts[2] in {"admin", "user_directory"}
        )
    if target == "app.common.domain.photo.PhotoReference":
        return (within(module, "app.modules") and parts[depth - 1] in {"account", "profile_photo"}) or module == "app.usecases.my_account.delete_account"
    if module == "app.modules.user.profile.repository" and target in {
        "app.modules.user.profile.interface.ProfileChanges", "app.modules.user.profile.interface.ProfileInfo",
    }:
        return True
    if module == "app.modules.user.directory.repository" and target in {
        "app.modules.user.directory.interface.NotificationRecipient",
    }:
        return True
    if module == "app.modules.notification.common.domain.mail" and target == "app.modules.notification.common.interface.MailJob":
        return True
    if target == "app.modules.admin.common.interface.AdminStatus" and (
        module in {"app.modules.admin.demo.domain.policy", "app.modules.admin.status.domain.policy"} or within(module, "app.usecases.admin")
    ):
        return True
    if module == "app.usecases.my_account.profile" and target in {
        "app.modules.user.profile.interface.ProfileChanges", "app.modules.user.profile.interface.ProfileInfo",
    }:
        return True
    if module == "app.usecases.billing_account.update_profile" and target == "app.modules.billing.account.interface.AddressFields":
        return True
    if target == "app.common.domain.email.Email" and (
        (within(module, "app.usecases") and len(parts) == 4)
        or (within(module, "app.modules") and len(parts) >= 4
            and (parts[depth - 1] == "identity" or parts[2] in {"user", "billing"})
            and parts[depth] in {"interface", "repository", "infrastructure"})
    ):
        return True
    if within(target, "app.usecases.contracts"):
        return False
    if module == "app.modules.api_key.domain.events" and target == "app.modules.api_key.interface.APIKeyInfo":
        return True
    if within(module,"app.usecases"):
        if within(target, "pydantic") or within(target, "app.routers"):
            return False
        if target == "app.injection.inject":
            return len(parts) == 4
        if len(parts) == 4 and (target in WORKFLOW_IMPORTS or within(target, f"app.usecases.{parts[2]}")):
            return True
        if target in {"app.modules.auth.authorization.interface.AccessSettings", "app.modules.auth.oauth.interface.OAuthSettings"}:
            return True
        if target in {
            "app.usecases.events": {"app.common.events.EventStream", "app.common.events.StreamItem"},
            "app.usecases.startup": {"app.common.application.ApplicationInfo"},
        }.get(".".join(parts[:3]), ()):
            return True
    if module == "app.modules.admin.status.module" and target == "app.common.health.StatusProbe":
        return True
    if module == "app.modules.billing.operations.module" and target == "app.common.health.IntegrationMonitor":
        return True
    if within(target, "app.infrastructure") and "provider" in dependency[3:]:
        if not (
            module == "app.main" or within(module, "app.cli") or within(module, "app.workers")
            or (within(module, "app.infrastructure") and module.endswith(".provider"))
        ):
            return False
    if module == "app.main" and any(
        within(target, path) for path in (
            "app.modules.billing", "app.services.billing",
            "app.config.runtime.billing_config",
        )
    ):
        return False
    if within(module, "app.usecases.user_directory") and target == "app.modules.user.directory.exceptions.DirectoryFailed":
        return True
    if within(module, "app.usecases.admin") and target in {
        "app.modules.admin.status.exceptions.StatusFailed", "app.modules.admin.demo.exceptions.DemoFailed",
    }:
        return True
    if module == "app.usecases.health.get_readiness":
        return standard or target == "app.common.health.DependencyProbe"
    if module == "app.workers.billing":
        return standard or target in {
            "app.infrastructure.database.provider.dispose_db", "app.workers.app.celery_app",
            "app.common.logging.get_logger",
            "app.usecases.billing_subscription.reconcile_subscriptions.reconcile_subscriptions",
        }
    if module == AUTH_DEPS:
        return standard or within(target, "fastapi") or target == "app.usecases.request_access.principal.Principal" or (
            within(target, "app.usecases.request_access") and len(dependency) == 5
            and dependency[-1].islower() and not dependency[-1].startswith("_")
        )
    if within(module, "app.routers.common") and within(target, "app.routers.v1"):
        return False
    if module == "app.routers.common.urls":
        return standard or target == "fastapi.Request"
    if module == V1 + "router":
        return target == "fastapi.APIRouter" or (
            target.startswith(V1) and target.removeprefix(V1) in ROUTE_WORKFLOWS
        )
    if module.startswith(V1):
        workflow = ROUTE_WORKFLOWS.get(module.removeprefix(V1))
        if module == V1 + "admin.responses":
            return standard or within(target, "pydantic")
        if module in COMMUNITY_RESPONSES:
            return target == "app.http.openapi.error_responses"
        if not workflow:
            return False
        if module.removeprefix(V1) in COMMUNITY_ROUTES:
            if target == "app.http.dependencies.cache.private_no_store":
                return True
            if target in {
                f"{V1}{workflow}.responses.{name}" for name in RESPONSE_CONSTANTS.get(workflow, ())
            }:
                return True
            if target in {
                f"{AUTH_DEPS}.OptionalTokenUser", f"{AUTH_DEPS}.SessionUser",
            }:
                return True
            if within(target, "app.http.dependencies.uploads"):
                return module.removeprefix(V1) in {
                    "BoardLayoutRoute": {"board.layout"},
                    "BoardMediaRoute": {"board_media"},
                    "parse_multipart_integer": {"board_media"},
                    "CanvasDocumentRoute": {"canvas.documents"},
                    "upload_chunks": {"asset", "board_media"},
                }.get(dependency[-1], ())
            if target == f"{AUTH_DEPS}.AdminUser":
                return parts[-1] == "interest"
        if target == V1 + "admin.responses.AdminStatusResponse":
            return workflow == "admin"
        if target == "app.injection.inject":
            return True
        if target == "app.http.responses.cookies.clear_refresh_cookies":
            return workflow in {"session", "my_account"}
        if target == "app.http.responses.cookies.with_refresh_cookies":
            return workflow in {"sign_in", "session", "oauth"}
        if target == "app.http.responses.cookies.RefreshSession":
            return workflow in {"sign_in", "session"}
        if target == "app.http.responses.cookies.RefreshRedirect":
            return workflow == "oauth"
        if target == "app.http.dependencies.forms.validate_password_form":
            return workflow == "sign_in"
        if within(target, "pydantic") or target in {"app.common.events.RealtimeEvent", "app.http.responses.sse.sse_frames"}:
            return True
        if any(within(target, group) for group in SHARED_SCHEMAS):
            return True
        if within(target, "app.usecases"):
            return (
                len(dependency) == 5 and dependency[2] == workflow
                and (dependency[-1][:1].isupper() or target in {
                    "app.usecases.admin.demo_access.require_demo_enabled",
                    "app.usecases.oauth.complete_login.failure_destination",
                })
            )
        if within(target, AUTH_DEPS):
            return target == f"{AUTH_DEPS}.CurrentUser" or workflow in {
                f"{AUTH_DEPS}.AdminUser": {"inquiry", "admin"},
                f"{AUTH_DEPS}.SessionUser": {"my_account"},
                f"{AUTH_DEPS}.DirectoryUser": {"user_directory"},
            }.get(target, ())
        if standard or within(target, "fastapi"):
            return True
        return target in {
            "app.http.openapi.error_responses",
            "app.http.dependencies.client.CurrentClient", "app.http.dependencies.forms.PasswordForm",
            "app.http.dependencies.cache.no_store", "app.http.dependencies.cookies.CurrentRefreshCookies",
            "app.http.dependencies.language.PreferredLanguage", "app.http.dependencies.language.AppLanguage",
            "app.http.dependencies.language.AcceptLanguage",
            "app.http.responses.cookies.REFRESH_COOKIE_HEADERS",
            "app.http.responses.cookies.REFRESH_COOKIE_NAME", "app.http.responses.cookies.REFRESH_SID_COOKIE_NAME",
        } or within(target, "app.http.dependencies.query") or (
            module.startswith("app.routers.v1.billing.") and within(target, "app.http.dependencies.billing")
        )
    if module == "app.usecases.request_access.principal":
        return standard or target in {"app.common.usecase.BaseOutput", "app.modules.user.account.interface.UserInfo"}
    if within(module, "app.usecases"):
        if len(parts) == 3:
            return within(target, module)
        if within(module, "app.usecases.billing_invoices") and target in {
            "app.modules.billing.invoice.interface.InvoiceDetail", "app.modules.billing.invoice.interface.InvoicePage",
        }:
            return True
        if module in {"app.usecases.billing_portal", "app.usecases.billing_portal.create_portal_session"} and target == "app.modules.billing.common.interface.HostedSetup":
            return True
        if within(module, "app.usecases.billing_subscription") and target in {
            "app.modules.billing.common.interface.HostedSetup", "app.modules.billing.checkout.interface.CheckoutStatus",
            "app.modules.billing.subscription.interface.SubscriptionInfo",
        }:
            return True
        if within(module, "app.usecases.billing_account") and target in {
            "app.modules.billing.common.interface.HostedSetup", "app.modules.billing.account.interface.HostedStatus",
            "app.modules.billing.account.interface.CardSetup", "app.modules.billing.account.interface.CardStatus",
            "app.modules.billing.account.interface.MethodPage", "app.modules.billing.account.interface.Profile",
        }:
            return True
        if module in {"app.usecases.billing_catalog", "app.usecases.billing_catalog.config"} and target == "app.modules.billing.common.interface.BillingSettings":
            return True
        if module in {"app.usecases.billing_catalog", "app.usecases.billing_catalog.plans"} and target == "app.modules.billing.catalog.interface.PlanCatalog":
            return True
        if within(module, "app.usecases.inquiry") and target in {
            "app.modules.inquiry.interface.InquiryChange", "app.usecases.inquiry.workflow.Output",
            "app.usecases.inquiry.workflow.InquiryWrite", "app.usecases.inquiry.workflow.with_requesters",
        }:
            return True
        if within(module, "app.usecases.inbox") and target in {
            "app.modules.notification.inbox.interface.InboxItemInfo", "app.modules.notification.inbox.interface.InboxSummaryInfo",
        }:
            return True
        # Only public, immutable result types used in these operations may cross the boundary.
        if target == "app.modules.user.account.interface.MailRecipient":
            return module in {
                "app.usecases.account_recovery.request_password_reset",
                "app.usecases.my_account.request_account_deletion_code",
                "app.usecases.my_account.request_password_change_code",
                "app.usecases.registration.resend_verification_email",
            }
        if module == "app.usecases.sign_in.login" and target == "app.usecases.request_access.principal.Principal":
            return True
        if module in {
            "app.usecases.developer_access.create_api_key", "app.usecases.developer_access.list_api_keys",
            "app.usecases.developer_access.update_api_key_status", "app.usecases.developer_access.delete_api_key",
        } and target == "app.modules.api_key.interface.APIKeyInfo":
            return True
        return standard or target in {
            "app.common.usecase.BaseInput", "app.common.usecase.BaseOutput",
            "app.common.usecase.BaseUseCase",
        } or (
            len(dependency) == module_depth(dependency) + 2 and dependency[:2] == ["app", "modules"]
            and dependency[-3] != "common" and dependency[-2] == "interface"
            and dependency[-1].endswith("Module")
        )
    if not within(module, "app.modules"):
        return True
    owner, layer = parts[depth - 1:depth + 1]
    if parts[2] == "notification" and owner != "inbox":
        owner = "notification"
    # Both board media and canvas assets use one image adapter. Cleanup owns
    # deletion only, so neither business module needs an object-store client.
    if module in {
        "app.modules.community.common.infrastructure.image_storage",
        "app.modules.community.cleanup.infrastructure.storage",
    } and target in {
        "app.infrastructure.object_storage.base.ObjectStorage",
        "app.infrastructure.object_storage.base.StorageError",
        "app.infrastructure.object_storage.base.StorageErrorCode",
        "app.infrastructure.object_storage.identity.StorageLocation",
    }:
        return True
    if owner == "notification" and dependency[0] in {"smtplib", "celery", "redis"}:
        return False
    if standard:
        return True
    if layer == "module" and parts[2] == "billing" and target in {
        "app.modules.billing.common.access.billing_settings",
        "app.modules.billing.common.access.payment_session",
        "app.modules.billing.common.access.validated_price",
        "app.modules.billing.common.access.current_subscriptions",
        "app.modules.billing.common.access.price_id_for",
        "app.modules.billing.common.access.portal_configuration_id",
        "app.modules.billing.common.access.resolve_customer_id",
    }:
        return True
    if layer == "exceptions" and parts[2] == "billing" and target == "app.modules.billing.common.exceptions.BillingError":
        return True
    if layer == "exceptions":
        return target in {"app.common.exceptions.DomainError", "app.common.exceptions.InvalidField"}
    if layer in {"module", "domain"} and within(target, "app.common.domain"):
        return True
    if parts[depth:] == ["infrastructure", "schema"] and target == "app.infrastructure.database.base.Base":
        return True
    if layer == "infrastructure" and (
        within(target,"app.config.runtime") or target in {
            "app.infrastructure.database.interface.CurrentSession",
            "app.infrastructure.database.interface.OpenSession",
        } or target in {
            "profile_photo":{"app.infrastructure.object_storage.base.ActiveStorage"},
            "inbox":{"app.modules.notification.inbox.domain.events.InboxRealtimeEventType",
                     "app.infrastructure.realtime.interface.NotificationPublisher"},
            "api_key":{"app.modules.api_key.domain.events.KeyPublisher", "app.infrastructure.realtime.interface.NotificationPublisher"},
        }.get(owner, ()) or (target=="app.infrastructure.redis.interface.RedisSource"
            and owner in {"session","login_attempt","verification","oauth"})
    ):
        return True
    if layer == "infrastructure" and dependency[0] != "app":
        return True
    if layer == "infrastructure" and target in ADAPTER_IMPORTS.get(owner, set()):
        return True
    if not within(target, "app.modules"):
        return False
    if layer == "access" and module == "app.modules.billing.common.access":
        layer = "module"
    if parts[2] == "community" and dependency[depth] == "interface":
        # Sibling references have already been rejected, including common -> leaf.
        return not dependency[-1].startswith("_") and (
            layer in {"module", "domain", "infrastructure", "repository"}
            or (layer == "interface" and owner != "common" and dependency[3] == "common")
        )
    if layer == "interface" and dependency[depth] == "interface":
        return depth == 4 and dependency[3] == "common" and owner != "common"
    return dependency[depth] in {
        "module": {"interface", "repository", "domain", "exceptions"},
        "interface": set(),
        "repository": {"domain", "exceptions"},
        "domain": {"domain", "exceptions"},
        "infrastructure": {"interface", "repository", "domain", "exceptions", "infrastructure"},
    }.get(layer, set())


def payment_adapter_leak(module: str, node: ast.AST) -> bool:
    if not module.startswith(("app.modules.billing.", "app.routers.v1.billing.",
                              "app.usecases.billing_", "app.http.dependencies.billing")):
        return False
    if ".infrastructure." in module:
        return False
    if isinstance(node, ast.keyword):
        return node.arg == "params" and module.startswith("app.modules.billing.")
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.startswith(("^cs_", "^pm_", "^seti_", "^in_")) or node.value in {
            "stripe-signature", "invoice.stripe.com", "pay.stripe.com", "proration_behavior",
            "payment_behavior", "b4a_managed", "customer.subscription.updated", "invoice.paid",
        }
    return False


def community_dependencies(module, tree, bindings, protocols):
    """Keep implementations in module.py and require constructor injection by contract."""
    for cls in tree.body:
        if not isinstance(cls, ast.ClassDef):
            continue
        if not module.endswith(".module"):
            if any(
                base in protocols and ".interface." in base and base.endswith("Module")
                for base in (qualified(node, bindings) for node in cls.bases)
            ):
                yield cls.lineno, "implement public community modules in module.py"
            continue
        for method in cls.body:
            if not isinstance(method, ast.FunctionDef) or method.name != "__init__":
                continue
            args = method.args
            for param in [*args.posonlyargs, *args.args, *args.kwonlyargs][1:]:
                if qualified(param.annotation, bindings) not in protocols:
                    yield param.lineno, f"inject a Protocol for {param.arg}"


def descendants(classes, roots):
    found = set(roots)
    while True:
        children = {name for name, bases in classes.items() if found.intersection(bases)}
        if children <= found:
            return found
        found |= children


def community_inputs(tree, bindings, models, requests):
    """HTTP bodies and query models are converted before crossing the workflow boundary."""
    for endpoint in tree.body:
        if not isinstance(endpoint, (ast.AsyncFunctionDef, ast.FunctionDef)) or not endpoint.decorator_list:
            continue
        transport = set()
        args = endpoint.args
        for param in [*args.posonlyargs, *args.args, *args.kwonlyargs]:
            if param.annotation is None:
                continue
            # Includes Annotated[QueryModel, Query()] and optional bodies.
            types = {qualified(node, bindings) for node in ast.walk(param.annotation)
                     if isinstance(node, (ast.Name, ast.Attribute))}
            if (types & models) - requests:
                yield param.lineno, f"request parameter {param.arg} must inherit RequestModel"
            if types & (requests | models | {"fastapi.Request", "fastapi.Response", "fastapi.UploadFile"}):
                transport.add(param.arg)
        for call in (node for node in ast.walk(endpoint) if isinstance(node, ast.Call)):
            target = qualified(call.func, bindings)
            if not (target.endswith(".execute") or within(target, "app.usecases")):
                continue
            for value in [*call.args, *(kw.value for kw in call.keywords)]:
                if (isinstance(value, ast.Name) and value.id in transport) or (
                    isinstance(value, ast.Call) and qualified(value.func, bindings) in models
                ):
                    yield value.lineno, "convert HTTP objects before passing them to a use case"


ROUTE_METHODS = {
    "get", "post", "put", "patch", "delete", "options", "head", "trace", "api_route", "websocket",
}


def non_endpoint_functions(tree: ast.Module, bindings: dict[str, str]):
    """Only inspect module-level functions. Model methods have their own validation rules."""
    routers = set()
    for node in tree.body:
        if not isinstance(node, (ast.Assign, ast.AnnAssign)) or not isinstance(node.value, ast.Call):
            continue
        if qualified(node.value.func, bindings) == "fastapi.APIRouter":
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            routers.update(target.id for target in targets if isinstance(target, ast.Name))

    for node in tree.body:
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if node.name.startswith("_") or not any(
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr in ROUTE_METHODS
            and isinstance(decorator.func.value, ast.Name)
            and decorator.func.value.id in routers
            for decorator in node.decorator_list
        ):
            yield node


def main() -> int:
    files = {}
    for path in sorted(APP.rglob("*.py")):
        parts = list(path.relative_to(APP.parent).with_suffix("").parts)
        if parts[-1] == "__init__":
            parts.pop()
        module = ".".join(parts)
        tree = ast.parse(path.read_text(), filename=str(path))
        refs = list(imports(tree, module, path.name == "__init__.py"))
        files[path] = (module, tree, refs)

    actions = {
        f"{module}.{node.name}"
        for module, tree, _ in files.values() if within(module, "app.usecases")
        for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and not node.name.startswith("_")
    }

    # A matching workflow may expose use cases and their input types, never
    # arbitrary classes imported by its implementation or internal outputs.
    route_contracts = {
        f"{module}.{node.name}"
        for module, tree, _ in files.values() if within(module, "app.usecases")
        for node in tree.body if isinstance(node, ast.ClassDef) and not node.name.startswith("_")
        if any(
            isinstance(parent, ast.Name) and parent.id in {"BaseInput", "BaseUseCase", "InquiryWrite"}
            for base in node.bases
            for parent in [base.value if isinstance(base, ast.Subscript) else base]
        )
    }

    # Infrastructure and contract classes may share the same short name.
    # Resolve constructor annotations against the actual Protocol declarations.
    community_protocols = set()
    community_data = set()
    for module, tree, refs in files.values():
        if not within(module, "app.modules.community"):
            continue
        bindings = {local: target for _, target, local, _ in refs}
        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            bases = {qualified(base, bindings) for base in node.bases}
            if "typing.Protocol" in bases:
                community_protocols.add(f"{module}.{node.name}")
            if bases & {"enum.Enum", "enum.StrEnum", "enum.IntEnum"} or any(
                qualified(d.func if isinstance(d, ast.Call) else d, bindings) == "dataclasses.dataclass"
                for d in node.decorator_list
            ):
                community_data.add(f"{module}.{node.name}")

    # Resolve shared field aliases separately from Pydantic models. Local router
    # forms can inherit each other, but only shared schema files are importable.
    schemas = set(SCHEMA_BASES)
    aliases = {}
    schema_helpers = set()
    classes = {}
    exports = {}
    for module, tree, refs in files.values():
        if module not in SHARED_SCHEMAS and module.removeprefix(V1) not in COMMUNITY_ROUTES:
            continue
        bindings = {
            local: target if not direct or local != target.split(".")[0] else local
            for _, target, local, direct in refs
        }
        for node, target, local, direct in refs:
            if not direct and any(within(target, group) for group in SHARED_SCHEMAS) and node in tree.body:
                exports[f"{module}.{local}"] = target
        for node in tree.body:
            if isinstance(node, ast.FunctionDef) and f"{module}.{node.name}" == PATCH_SCHEMA:
                schema_helpers.add(PATCH_SCHEMA)
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and (base := annotated_base(node.value, bindings))):
                name = node.targets[0].id
                bindings[name] = f"{module}.{name}"
                aliases[bindings[name]] = [base]
            if isinstance(node, ast.ClassDef):
                bindings[node.name] = f"{module}.{node.name}"
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                classes[f"{module}.{node.name}"] = [
                    qualified(base, bindings) for base in node.bases
                ]
    scalars = {"str", "int", "uuid.UUID", "app.common.domain.email.Email"}
    schemas.update(descendants(aliases, scalars) - scalars)
    while True:
        discovered = {
            name
            for name, bases in classes.items()
            if any(base in schemas for base in bases)
            and all(base in schemas or base == "typing.Generic" for base in bases)
        }
        discovered.update(name for name, target in exports.items() if target in schemas and name not in classes)
        if discovered <= schemas:
            break
        schemas |= discovered

    models = descendants(classes, {"pydantic.BaseModel", "pydantic.RootModel"})
    requests = descendants(classes, {REQUEST_MODEL})
    errors = []
    for path, (module, tree, refs) in files.items():
        if module.startswith("app.common.domain.community.") and module not in COMMUNITY_RULES:
            errors.append(f"{path.relative_to(ROOT)}: keep community contracts in module interfaces")
        if within(module, "app.usecases.contracts") or within(module, "app.core") or within(module, "app.common.providers"):
            errors.append(f"{path.relative_to(ROOT)}: retired package")
        if (within(module, "app.modules") or within(module, "app.routers.v1")) and path.name == "__init__.py" and tree.body:
            errors.append(f"{path.relative_to(ROOT)}: module package entry points must stay empty")
        if within(module, "app.modules") and path.name != "__init__.py":
            parts = module.split(".")
            if len(parts) <= module_depth(parts) or (parts[3] == "common" and path.name == "module.py"):
                errors.append(f"{path.relative_to(ROOT)}: groups and shared packages cannot host modules")
        router = within(module, "app.routers")
        lower = any(
            within(module, f"app.{layer}")
            for layer in ("workers", "modules", "usecases")
        )
        config_owner = module in {
            "app.config.application", "app.config.runtime",
            "app.cli.manage_user_role",  # EMAIL and ROLE are CLI inputs.
        } or (".infrastructure." in module and module.endswith(".config"))
        restricted = any(
            within(module, "app." + layer)
            for layer in ("services", "routers", "http", "models", "utils", "usecases", "modules")
        )
        bindings = {
            local: target if not direct or local != target.split(".")[0] else local
            for _, target, local, direct in refs
        }
        if module == "app.common.community_errors":
            for cls in tree.body:
                if isinstance(cls, ast.ClassDef) and not (
                    cls.name.endswith("ErrorCode") and any(qualified(base, bindings) == "enum.StrEnum" for base in cls.bases)
                ):
                    errors.append(f"{path.relative_to(ROOT)}:{cls.lineno}: only shared StrEnum error codes belong here")
        if module.removeprefix(V1) in COMMUNITY_ROUTES:
            bindings.update({cls.name: f"{module}.{cls.name}" for cls in tree.body if isinstance(cls, ast.ClassDef)})
            for line, reason in community_inputs(tree, bindings, models, requests):
                errors.append(f"{path.relative_to(ROOT)}:{line}: {reason}")
        if within(module, "app.modules.community"):
            for line, reason in community_dependencies(module, tree, bindings, community_protocols):
                errors.append(f"{path.relative_to(ROOT)}:{line}: {reason}")
        if module.startswith(V1):
            for function in non_endpoint_functions(tree, bindings):
                errors.append(
                    f"{path.relative_to(ROOT)}:{function.lineno}: {function.name} must be a public "
                    "APIRouter endpoint. Move shared router helpers to app.routers.common."
                )
        if not config_owner:
            for node in ast.walk(tree):
                if payment_adapter_leak(module, node):
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: keep payment provider details in the adapter")
                if isinstance(node, (ast.Attribute, ast.Name)) and qualified(node, bindings) in {
                    "os.getenv", "os.environ", "os.environb", "os.getenvb",
                    "dotenv.load_dotenv", "dotenv.dotenv_values", "pydantic_settings.BaseSettings",
                }:
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: read environment only in configuration")
        if path.name == "__init__.py" and within(module, "app.usecases") and tree.body:
            errors.append(f"{path.relative_to(ROOT)}: use case package initializers must stay empty")
        for node, target, local, direct in refs:
            reason = None
            if within(module, "app.common") and target.startswith("app.") and not within(target, "app.common"):
                reason = "common contracts must stay independent of wiring and adapters"
            if within(module, "app.infrastructure") and target.startswith("app.") and not (
                within(target, "app.infrastructure") or (
                    (module.endswith(".provider") or module == "app.infrastructure.observability.display")
                    and within(target, "app.config.runtime") and target.endswith("_config")
                ) or (
                    within(module, "app.infrastructure.observability")
                    and target in {"app.config.runtime.application_config", "app.config.runtime.telemetry_config"}
                ) or any(
                    within(target, prefix) for prefix in (
                        "app.common.exceptions", "app.common.transaction", "app.common.usecase",
                        "app.common.logging", "app.common.events", "app.common.health", "app.common.application"
                    )
                )
            ):
                reason = "shared infrastructure must be independent of domains and application wiring"
            adapter = within(module, "app.modules") and ".infrastructure." in module
            settings = {
                "app.http.dependencies.billing": {"app.config.runtime.billing_inputs"},
                "app.http.dependencies.client": {"app.config.runtime.trust_proxy_headers"},
                "app.http.responses.cookies": {"app.config.runtime.cookie_path", "app.config.runtime.cookie_lifetime"},
            }
            if restricted and not adapter and target not in settings.get(module, ()) and (within(target, "app.config") or (
                ".infrastructure." in target and "config" in target.split(".") and ".infrastructure." not in module
            )):
                reason = "inject policies or adapters instead of importing configuration"
            if not modular_import_allowed(module, target):
                reason = "use public module contracts and keep adapters isolated"

            if (within(module, "app.usecases") or within(module, "app.modules.community")) and (
                within(target, "app.modules.community") and ".interface." in target
            ):
                if target not in community_data and target not in community_protocols:
                    reason = "import a public dataclass, enum or Protocol declared in the interface"
                elif target in community_protocols and not within(module, "app.usecases") and (
                    not module.endswith(".module") or not target.startswith(module.rpartition(".")[0] + ".interface.")
                ):
                    reason = "only the module implementation may import its own module Protocol"
            if lower and any(
                within(target, prefix) for prefix in ("app.routers", "app.main")
            ):
                reason = "lower layers must not depend on routers or app.main"
            if (router or within(module, "app.http")) and within(target, "app.usecases") and (
                target not in actions and not (router and target in route_contracts) and not (module == AUTH_DEPS and target == "app.usecases.request_access.principal.Principal")
            ):
                reason = "import only public use cases, input types and approved HTTP entry points"
            if router and within(target, "app.infrastructure"):
                reason = "routers must not import infrastructure directly"
            if router and any(within(target, prefix) for prefix in DB_MODULES):
                reason = "routers must delegate database work to services"
            if (
                router
                and any(within(target, group) for group in SHARED_SCHEMAS)
                and (direct or (target not in schemas and target not in schema_helpers))
            ):
                reason = "routers may import model schemas/enums only, not ORM/repositories/modules"
            if reason:
                errors.append(
                    f"{path.relative_to(ROOT)}:{node.lineno}: {reason} ({target})"
                )
        # Dynamic imports hide dependencies from this static contract.
        if router or within(module, "app.http") or lower:
            validation_errors = {
                statement for model in tree.body if isinstance(model, ast.ClassDef)
                and any(qualified(base, bindings) in models | requests for base in model.bases)
                for method in model.body if isinstance(method, ast.FunctionDef)
                and any(isinstance(d, ast.Call) and qualified(d.func, bindings) in {
                    "pydantic.field_validator", "pydantic.model_validator"
                } for d in method.decorator_list)
                for statement in ast.walk(method) if isinstance(statement, ast.Raise)
                and isinstance(statement.exc, ast.Call) and qualified(statement.exc.func, bindings) == "ValueError"
            } if router else set()
            for node in ast.walk(tree):
                workflow_route = module.startswith(V1)
                if workflow_route and isinstance(node, ast.Attribute) and node.attr == "state":
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: route must not read infrastructure from app state")
                if (workflow_route or module == AUTH_DEPS or within(module, "app.usecases")) and isinstance(node, (ast.Try, ast.TryStar, ast.Raise)) and node not in validation_errors:
                    errors.append(f"{path.relative_to(ROOT)}:{node.lineno}: modules own domain errors")
                if isinstance(node, ast.Call) and qualified(node.func, bindings) in {
                    "__import__",
                    "builtins.__import__",
                    "importlib.import_module",
                }:
                    errors.append(
                        f"{path.relative_to(ROOT)}:{node.lineno}: use static imports in layered application code"
                    )
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"Backend architecture check passed ({len(files)} Python files)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
