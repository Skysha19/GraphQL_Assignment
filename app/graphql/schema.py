import strawberry
from strawberry.fastapi import GraphQLRouter

from app.graphql.mutations.auth import AuthMutation


@strawberry.type
class Query:
    @strawberry.field
    def health(self) -> str:
        return "OK"
    
    @strawberry.field
    def api_version(self) -> str:
        return "1.0.0"


@strawberry.type
class Mutation:
    @strawberry.field
    def auth(self) -> AuthMutation:
        return AuthMutation()


schema = strawberry.Schema(
    query=Query,
    mutation=Mutation,
)


def get_graphql_router() -> GraphQLRouter:
    return GraphQLRouter(schema)
