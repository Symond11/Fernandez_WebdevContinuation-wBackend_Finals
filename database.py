from pathlib import Path
from sqlmodel import Session, SQLModel, create_engine

engine = create_engine("sqlite:///" + str(Path(__file__).with_name("database.db")),
                       connect_args={"check_same_thread": False})


def create_db_and_tables():
    SQLModel.metadata.create_all(engine)


def get_db():
    with Session(engine) as session:
        yield session
