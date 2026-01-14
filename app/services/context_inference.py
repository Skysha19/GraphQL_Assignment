import enum
from dataclasses import dataclass
from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.organization import Organization, OrganizationDomain


class ContextType(enum.Enum):
    D2C = "d2c"
    B2B_SINGLE_ORG = "b2b_single"
    B2B_MULTI_ORG = "b2b_multi"


@dataclass
class AuthContext:
    context_type: ContextType
    domain: str
    organizations: List[Organization]
    selected_org: Optional[Organization] = None
    
    @property
    def is_d2c(self) -> bool:
        return self.context_type == ContextType.D2C
    
    @property
    def is_b2b(self) -> bool:
        return self.context_type in (ContextType.B2B_SINGLE_ORG, ContextType.B2B_MULTI_ORG)
    
    @property
    def requires_org_selection(self) -> bool:
        return self.context_type == ContextType.B2B_MULTI_ORG and self.selected_org is None


class ContextInferenceService:
    def extract_domain(self, identifier: str) -> Optional[str]:
        if '@' not in identifier:
            return None
        
        parts = identifier.lower().split('@')
        if len(parts) != 2:
            return None
        
        return parts[1].strip()
    
    async def infer_context(
        self,
        db: AsyncSession,
        identifier: str,
        selected_org_id: Optional[str] = None,
    ) -> AuthContext:
        domain = self.extract_domain(identifier)
        
        if not domain:
            return AuthContext(
                context_type=ContextType.D2C,
                domain="",
                organizations=[],
            )
        
        organizations = await self._find_organizations_by_domain(db, domain)
        
        if not organizations:
            return AuthContext(
                context_type=ContextType.D2C,
                domain=domain,
                organizations=[],
            )
        
        selected_org = None
        if selected_org_id:
            selected_org = next(
                (org for org in organizations if org.id == selected_org_id),
                None
            )
        
        if len(organizations) == 1:
            return AuthContext(
                context_type=ContextType.B2B_SINGLE_ORG,
                domain=domain,
                organizations=organizations,
                selected_org=organizations[0],
            )
        
        return AuthContext(
            context_type=ContextType.B2B_MULTI_ORG,
            domain=domain,
            organizations=organizations,
            selected_org=selected_org,
        )
    
    async def _find_organizations_by_domain(
        self,
        db: AsyncSession,
        domain: str,
    ) -> List[Organization]:
        query = (
            select(Organization)
            .join(OrganizationDomain, Organization.id == OrganizationDomain.organization_id)
            .where(
                OrganizationDomain.domain == domain.lower(),
                Organization.is_active == True,
            )
        )
        
        result = await db.execute(query)
        return list(result.scalars().all())
    
    async def get_organization_by_id(
        self,
        db: AsyncSession,
        org_id: str,
    ) -> Optional[Organization]:
        query = select(Organization).where(
            Organization.id == org_id,
            Organization.is_active == True,
        )
        result = await db.execute(query)
        return result.scalar_one_or_none()


context_inference_service = ContextInferenceService()
