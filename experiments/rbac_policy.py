"""Detached access-policy contract for a future authenticated enterprise pilot.

No network listener, accounts, credentials or authentication are implemented. The
principal must eventually come only from validated organizational identity middleware;
never construct it from request-supplied role/organization headers. Desktop is unchanged.
"""
from dataclasses import dataclass
from typing import FrozenSet,Optional

ROLES=frozenset({'viewer','analyst','manager','organization_admin'})
@dataclass(frozen=True)
class Principal:
    organization: str
    subject: str
    roles: FrozenSet[str]

@dataclass(frozen=True)
class Resource:
    organization: str
    owner: str
    shared_subjects: FrozenSet[str]=frozenset()

# Owner editing rights are not inherited from sharing. An admin cannot read boards by default.
def allowed(principal: Optional[Principal],action: str,resource: Resource)->bool:
    if not isinstance(principal,Principal) or not isinstance(resource,Resource) or not principal.organization or not principal.subject or not isinstance(principal.roles,frozenset) or not principal.roles or not principal.roles<=ROLES:return False
    if not resource.organization or principal.organization!=resource.organization:return False
    roles=principal.roles;owner=principal.subject==resource.owner;shared=principal.subject in resource.shared_subjects;reader=bool(roles&{'viewer','analyst','manager'});editor=bool(roles&{'analyst','manager'})
    if action=='read_aggregate':return reader
    if action=='create_board':return editor and owner
    if action=='read_board':return reader and (owner or shared)
    if action=='export_board':return editor and (owner or shared)
    if action in {'edit_board','delete_board','share_board'}:return editor and owner
    if action=='manage_members':return 'organization_admin' in roles
    return False
