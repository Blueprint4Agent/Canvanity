"""Exercise account deletion and its real database guards without external notifications."""

from unittest.mock import create_autospec

from app.injection import container
from app.modules.auth.authorization.interface import AccessSettings
from app.modules.auth.session.interface import SessionModule
from app.modules.auth.verification.interface import VerificationModule
from app.modules.billing.checkout.interface import BillingCheckoutModule
from app.modules.community.account.interface import CommunityAccountModule
from app.modules.notification.outbox.interface import OutboxModule
from app.modules.user.account.interface import AccountModule
from app.modules.user.profile_photo.interface import ProfilePhotoModule
from app.usecases.my_account.delete_account import DeleteAccount, Input


async def delete_account(user_id: int, email: str) -> None:
    dependencies = container()
    operation = DeleteAccount(
        community=dependencies.resolve(CommunityAccountModule),
        user=dependencies.resolve(AccountModule),
        billing=dependencies.resolve(BillingCheckoutModule),
        verification=create_autospec(VerificationModule, instance=True),
        outbox=create_autospec(OutboxModule, instance=True),
        photos=create_autospec(ProfilePhotoModule, instance=True),
        session=create_autospec(SessionModule, instance=True),
        access=create_autospec(AccessSettings, instance=True),
    )
    await operation.execute(Input(user_id=user_id, email=email, code="123456", language="ko"))
