"""Shared API dependencies and resource-ownership checks.

Authentication policies remain separate:
- get_current_user: session cookie or personal API token.
- get_session_user: session cookie only.
- get_admin_user: session cookie for a configured administrator.

Keep the original authentication/database callables so FastAPI dependency
caching and dependency_overrides behave the same across every router.
"""

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.security.auth import get_admin_user, get_current_user, get_session_user
from app.services.products.product_service import product_belongs_to_owner
from database.connection import get_db
from database.models import User


__all__ = ["get_db", "get_current_user", "get_session_user", "get_admin_user", "require_owned_product"]


def require_owned_product(
    product_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> None:
    """Resolve the owner from authentication, never from client-supplied IDs."""
    if not product_belongs_to_owner(db, product_id, user.id):
        raise HTTPException(404, "Product not found")
