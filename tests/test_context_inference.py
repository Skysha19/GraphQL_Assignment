import pytest
import uuid
from app.services.context_inference import (
    context_inference_service,
    ContextType,
)
from app.models.organization import Organization, OrganizationDomain


class TestDomainExtraction:
    
    def test_valid_email_extracts_domain(self):
        domain = context_inference_service.extract_domain("user@example.com")
        assert domain == "example.com"
    
    def test_email_with_subdomain(self):
        domain = context_inference_service.extract_domain("user@mail.example.com")
        assert domain == "mail.example.com"
    
    def test_uppercase_email_normalized(self):
        domain = context_inference_service.extract_domain("User@EXAMPLE.COM")
        assert domain == "example.com"
    
    def test_no_at_symbol_returns_none(self):
        domain = context_inference_service.extract_domain("username")
        assert domain is None
    
    def test_multiple_at_symbols_returns_none(self):
        domain = context_inference_service.extract_domain("user@foo@bar.com")
        assert domain is None
    
    def test_empty_string_returns_none(self):
        domain = context_inference_service.extract_domain("")
        assert domain is None


class TestContextInference:
    
    @pytest.mark.asyncio
    async def test_d2c_for_unmapped_domain(self, db_session):
        context = await context_inference_service.infer_context(
            db_session, "user@gmail.com"
        )
        
        assert context.context_type == ContextType.D2C
        assert context.domain == "gmail.com"
        assert len(context.organizations) == 0
        assert context.is_d2c is True
        assert context.is_b2b is False
    
    @pytest.mark.asyncio
    async def test_b2b_single_org(self, db_session, b2b_org):
        context = await context_inference_service.infer_context(
            db_session, "user@testcorp.com"
        )
        
        assert context.context_type == ContextType.B2B_SINGLE_ORG
        assert context.domain == "testcorp.com"
        assert len(context.organizations) == 1
        assert context.selected_org == context.organizations[0]
        assert context.is_b2b is True
    
    @pytest.mark.asyncio
    async def test_b2b_multi_org(self, db_session):
        org1 = Organization(
            id=str(uuid.uuid4()),
            name="Org One",
            display_name="Org One",
            slug="org1",
            is_active=True,
        )
        org2 = Organization(
            id=str(uuid.uuid4()),
            name="Org Two",
            display_name="Org Two",
            slug="org2",
            is_active=True,
        )
        db_session.add_all([org1, org2])
        
        domain1 = OrganizationDomain(
            id=str(uuid.uuid4()),
            domain="shared.com",
            organization_id=org1.id,
            is_verified=True,
        )
        domain2 = OrganizationDomain(
            id=str(uuid.uuid4()),
            domain="shared.com",
            organization_id=org2.id,
            is_verified=True,
        )
        db_session.add_all([domain1, domain2])
        await db_session.commit()
        
        context = await context_inference_service.infer_context(
            db_session, "user@shared.com"
        )
        
        assert context.context_type == ContextType.B2B_MULTI_ORG
        assert context.domain == "shared.com"
        assert len(context.organizations) == 2
        assert context.selected_org is None
        assert context.requires_org_selection is True
    
    @pytest.mark.asyncio
    async def test_b2b_multi_with_selection(self, db_session):
        org1 = Organization(
            id=str(uuid.uuid4()),
            name="Org One",
            display_name="Org One",
            slug="org1",
            is_active=True,
        )
        org2 = Organization(
            id=str(uuid.uuid4()),
            name="Org Two",
            display_name="Org Two",
            slug="org2",
            is_active=True,
        )
        db_session.add_all([org1, org2])
        
        domain1 = OrganizationDomain(
            id=str(uuid.uuid4()),
            domain="shared2.com",
            organization_id=org1.id,
            is_verified=True,
        )
        domain2 = OrganizationDomain(
            id=str(uuid.uuid4()),
            domain="shared2.com",
            organization_id=org2.id,
            is_verified=True,
        )
        db_session.add_all([domain1, domain2])
        await db_session.commit()
        
        context = await context_inference_service.infer_context(
            db_session, "user@shared2.com", selected_org_id=org1.id
        )
        
        assert context.context_type == ContextType.B2B_MULTI_ORG
        assert context.selected_org == org1
        assert context.requires_org_selection is False
    
    @pytest.mark.asyncio
    async def test_non_email_returns_d2c(self, db_session):
        context = await context_inference_service.infer_context(
            db_session, "username123"
        )
        
        assert context.context_type == ContextType.D2C
        assert context.domain == ""
