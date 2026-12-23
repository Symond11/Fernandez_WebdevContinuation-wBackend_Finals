import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlmodel import Session, delete, select

from auth import current_session, issue_token, password_hash
from database import create_db_and_tables, get_db
from models import Comment, LoginSession, Post, PostLike, Users


@asynccontextmanager
async def lifespan(app):
    create_db_and_tables()
    yield


app = FastAPI(title="HAVEN", lifespan=lifespan)
root = Path(__file__).parent


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100, pattern=r"\S")
    password: str = Field(min_length=1, max_length=1024)


class Signup(Credentials):
    display_name: str = Field(default="", max_length=100)


class Bio(BaseModel):
    model_config = ConfigDict(extra='forbid')
    bio: str = Field(max_length=500)


class TextBody(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    content: str = Field(min_length=1, max_length=2000)


class Message(TextBody):
    tag: Literal["shielded", "zeroscrape", "ephemeral"] = "shielded"


@app.post("/register", status_code=201)
def register(data: Signup, db: Session = Depends(get_db)):
    name = data.name.strip()
    if len(data.password) < 8:
        raise HTTPException(422, "Use at least 8 characters for your password.")
    hashed = password_hash.hash(data.password)
    # Check and insert under the same SQLite write lock.
    db.execute(text("BEGIN IMMEDIATE"))
    if db.exec(select(Users).where(Users.name == name)).first():
        raise HTTPException(409, "That username is already registered.")
    user = Users(name=name, password=hashed, display_name=data.display_name.strip() or name)
    db.add(user)
    db.commit()
    return {"status": "success", "data": {"id": user.id, "name": name}}


@app.post("/login")
def login(data: Credentials, db: Session = Depends(get_db)):
    user = db.exec(select(Users).where(Users.name == data.name.strip())).first()
    if user and password_hash.verify(data.password, user.password):
        profile = {"username": user.name, "displayName": user.display_name, "bio": user.bio}
        return {"access_token": issue_token(db, user), "token_type": "bearer", "user": profile}
    raise HTTPException(401, "Invalid username or password.")


@app.post("/logout")
def logout(login: LoginSession = Depends(current_session), db: Session = Depends(get_db)):
    db.delete(login)
    db.commit()
    return {"status": "success"}


@app.get("/posts")
def feed(login: LoginSession = Depends(current_session), db: Session = Depends(get_db)):
    rows = db.exec(select(Post, Users.name, Users.display_name).join(Users, Users.id == Post.author_id)
                   .order_by(Post.id.desc())).all()
    comments = {}
    for comment, author in db.exec(select(Comment, Users.display_name).join(
            Users, Users.id == Comment.user_id).order_by(Comment.id)):
        comments.setdefault(comment.post_id, []).append({"author": author, "text": comment.text})
    likes = {}
    for like in db.exec(select(PostLike)):
        likes.setdefault(like.post_id, set()).add(like.user_id)
    return {"name": db.get(Users, login.user_id).name, "posts": [
        {**post.model_dump(), "author": display, "username": name, "comments": comments.get(post.id, []), "mine": post.author_id == login.user_id,
         "likes": len(likes.get(post.id, ())), "liked": login.user_id in likes.get(post.id, ())}
        for post, name, display in rows]}


@app.post("/posts", status_code=201)
def publish(message: Message, login: LoginSession = Depends(current_session),
            db: Session = Depends(get_db)):
    post = Post(**message.model_dump(), author_id=login.user_id, created=int(time.time()))
    db.add(post)
    db.commit()
    return {"id": post.id}


def owned_post(post_id: int, login: LoginSession = Depends(current_session),
               db: Session = Depends(get_db)):
    post = db.get(Post, post_id)
    if not post:
        raise HTTPException(404, "Post not found.")
    if post.author_id != login.user_id:
        raise HTTPException(403, "Only the author can change this post.")
    return post


@app.put("/posts/{post_id}")
def edit(message: TextBody, post: Post = Depends(owned_post), db: Session = Depends(get_db)):
    post.content = message.content
    db.commit()
    return {"status": "success"}


@app.delete("/posts/{post_id}")
def remove(post: Post = Depends(owned_post), db: Session = Depends(get_db)):
    db.exec(delete(Comment).where(Comment.post_id == post.id))
    db.exec(delete(PostLike).where(PostLike.post_id == post.id))
    db.delete(post)
    db.commit()
    return {"status": "success"}


@app.post("/posts/{post_id}/like")
def toggle_like(post_id: int, login: LoginSession = Depends(current_session),
                db: Session = Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    if not db.get(Post, post_id):
        raise HTTPException(404, "Post not found.")
    like = db.get(PostLike, (login.user_id, post_id))
    if like:
        db.delete(like)
    else:
        db.add(PostLike(user_id=login.user_id, post_id=post_id))
    db.commit()
    return {"liked": like is None}


@app.get("/me")
def profile(login: LoginSession = Depends(current_session), db: Session = Depends(get_db)):
    user = db.get(Users, login.user_id)
    return {"username": user.name, "displayName": user.display_name, "bio": user.bio}


@app.put("/me")
def save_bio(data: Bio, login: LoginSession = Depends(current_session), db: Session = Depends(get_db)):
    user = db.get(Users, login.user_id)
    user.bio = data.bio.strip()
    db.commit()
    return {"bio": user.bio}


@app.post("/posts/{post_id}/comments", status_code=201)
def reply(post_id: int, data: TextBody, login: LoginSession = Depends(current_session),
          db: Session = Depends(get_db)):
    if not db.get(Post, post_id):
        raise HTTPException(404, "Post not found.")
    db.add(Comment(post_id=post_id, user_id=login.user_id, text=data.content))
    db.commit()
    return {"status": "success"}


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def home():
    return FileResponse(root / "index.html")


for folder in ("pages", "src", "assets"):
    app.mount("/" + folder, StaticFiles(directory=root / folder))
