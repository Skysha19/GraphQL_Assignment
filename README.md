# GraphQL Context-Aware Login Service

A unified login service supporting both D2C (Direct-to-Consumer) and B2B (Business-to-Business) users through a single GraphQL mutation.

## Features

- **Single Login Mutation**: One endpoint for all authentication flows
- **Context Inference**: Automatically detects D2C vs B2B from email domain
- **Polymorphic Responses**: Type-safe responses for each auth scenario
- **MFA Support**: TOTP, SMS, and Email with automatic fallback
- **Security First**: Rate limiting, timing attack prevention, generic errors

## Quick Start

### 1. Install Dependencies

```bash
cd /Users/skysha/Desktop/GraphQL_Assignment
pip install -r requirements.txt
```

### 2. Run the Server

```bash
uvicorn app.main:app --reload
```

### 3. Open GraphQL Playground

Navigate to: http://localhost:8000/graphql

### 4. Test Login Mutations

**D2C Login**:
```graphql
mutation {
  auth {
    login(input: {
      identifier: "john.doe@gmail.com"
      secret: "Password123!"
    }) {
      ... on LoginSuccess {
        accessToken
        correlationId
        userContext {
          email
          isB2b
        }
      }
      ... on LoginFailure {
        code
        message
        correlationId
      }
    }
  }
}
```

**B2B with MFA**:
```graphql
mutation {
  auth {
    login(input: {
      identifier: "bob@techstart.io"
      secret: "SecurePass456!"
    }) {
      ... on MFAChallenge {
        challengeType
        sessionToken
        maskedDestination
        correlationId
      }
    }
  }
}
```

**Multi-Org Domain**:
```graphql
mutation {
  auth {
    login(input: {
      identifier: "contractor@shared-domain.com"
      secret: "Contractor123!"
    }) {
      ... on OrgSelectionChallenge {
        organizations {
          id
          displayName
        }
        sessionToken
        correlationId
      }
    }
  }
}
```

## Test Users

| Email | Password | Scenario |
|-------|----------|----------|
| john.doe@gmail.com | Password123! | D2C user |
| alice@acme.com | - | B2B SSO redirect |
| bob@techstart.io | SecurePass456! | B2B with MFA |
| charlie@techstart.io | NoMFA789! | B2B needs MFA enrollment |
| diana@globalcorp.com | GlobalPass! | B2B hybrid + IP restrictions |
| contractor@shared-domain.com | Contractor123! | Multi-org selection |

## Project Structure

```
GraphQL_Assignment/
├── app/
│   ├── main.py              # FastAPI application
│   ├── config.py            # Configuration
│   ├── database.py          # Database setup
│   ├── seed.py              # Test data
│   ├── models/              # SQLAlchemy models
│   ├── services/            # Business logic
│   ├── graphql/             # GraphQL schema
│   └── middleware/          # Request middleware
├── docs/
│   ├── DESIGN.md            # Design decisions
│   ├── SECURITY.md          # Security documentation
│   └── LOGIN_FLOW.md        # State machine
├── tests/                   # Test suite
└── requirements.txt
```

## Documentation

- [Design Decisions](docs/DESIGN.md)
- [Security Documentation](docs/SECURITY.md)
- [Login Flow State Machine](docs/LOGIN_FLOW.md)
- [Production Enhancements](docs/PRODUCTION_ENHANCEMENTS.md) 
- [Prometheus Metrics Guide](docs/METRICS.md) 

## API Documentation

- OpenAPI: http://localhost:8000/docs
- GraphQL Playground: http://localhost:8000/graphql
- Prometheus Metrics: http://localhost:8000/metrics 

## Production Features

This service includes production-ready enhancements:

✅ **Pydantic Settings** - Type-safe configuration with validation  
✅ **Structured Logging** - JSON logs with correlation IDs (using structlog)  
✅ **Prometheus Metrics** - Performance monitoring and alerting  
✅ **Alembic Migrations** - Database version control  

See [Production Enhancements](docs/PRODUCTION_ENHANCEMENTS.md) for details.