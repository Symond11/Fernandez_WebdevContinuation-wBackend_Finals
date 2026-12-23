from sqlmodel import Field, SQLModel


class Users(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    password: str
    display_name: str = ""
    bio: str = ""


class Post(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True, sa_column_kwargs={"autoincrement": True})
    author_id: int = Field(foreign_key="users.id")
    tag: str
    content: str
    created: int

    __table_args__ = {"sqlite_autoincrement": True}


class PostLike(SQLModel, table=True):
    user_id: int = Field(foreign_key="users.id", primary_key=True)
    post_id: int = Field(foreign_key="post.id", primary_key=True)


class LoginSession(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: int = Field(foreign_key="users.id")
    expires: int


class Comment(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    post_id: int = Field(foreign_key="post.id")
    user_id: int = Field(foreign_key="users.id")
    text: str
