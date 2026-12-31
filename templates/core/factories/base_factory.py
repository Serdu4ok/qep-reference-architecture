from typing import Generic, TypeVar

from faker import Faker

from core.models.base_entity import BaseEntity

T = TypeVar("T", bound=BaseEntity)


class BaseFactory(Generic[T]):
    """
    Generic factory for creating test entities.

    Usage:
        class UserFactory(BaseFactory[User]):
            model = User

            def create(self, **overrides) -> User:
                return self.model(
                    name=self.faker.name(),
                    email=self.faker.email(),
                    **overrides,
                )

    """

    model: type[T]

    def __init__(self) -> None:
        self.faker: Faker = Faker()

    def create(self, **overrides) -> T:
        raise NotImplementedError(
            f"{self.__class__.__name__}.create() not implemented"
        )

    def create_batch(self, n: int, **overrides) -> list[T]:
        return [self.create(**overrides) for _ in range(n)]
