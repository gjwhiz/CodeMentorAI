from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

from codementorai.config import Settings


class Database:
    def __init__(self, configuration: Settings | URL) -> None:
        self.engine = create_engine(
            configuration.database_url if isinstance(configuration, Settings) else configuration,
            pool_pre_ping=True,
            pool_timeout=2,
            hide_parameters=True,
            connect_args={"connect_timeout": 2, "options": "-c statement_timeout=2000"},
        )
        self.session = sessionmaker(bind=self.engine)

    def close(self) -> None:
        self.engine.dispose()
