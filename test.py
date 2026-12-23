import unittest
from unittest.mock import patch

import jwt
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool
from sqlmodel import create_engine, Session, select

from app import app
from auth import SECRET, password_hash
from models import Users


class CommunityTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", poolclass=StaticPool,
                               connect_args={"check_same_thread": False})
        self.engine = engine
        self.addCleanup(engine.dispose)
        self.enterContext(patch("database.engine", engine))
        self.client = self.enterContext(TestClient(app))
        self.account = {"name": "Ridge", "password": "coffee123"}
        self.post = {"content": "Try it iced."}

    def member(self, name):
        data = dict(self.account, name=name)
        self.assertEqual(self.client.post("/register", json=data).status_code, 201)
        token = self.client.post("/login", json=data).json()["access_token"]
        return {"Authorization": "Bearer " + token}

    def test_registration(self):
        self.member("Ridge")
        with Session(self.engine) as db:
            stored = db.exec(select(Users)).one().password
            self.assertTrue(password_hash.verify("coffee123", stored))
        self.assertEqual(self.client.post("/register", json=self.account).status_code, 409)
        self.assertEqual(self.client.post("/login", json=dict(self.account, password="wrong")).status_code, 401)

    def test_sessions(self):
        c = self.client
        self.assertEqual(c.get("/posts").status_code, 401)
        self.assertEqual(c.post("/posts", json=self.post).status_code, 401)
        auth = self.member("Ana")
        claims = jwt.decode(auth["Authorization"].split()[1], SECRET, algorithms=["HS256"])
        for token in [jwt.encode(dict(claims, exp=1), SECRET), jwt.encode(claims, "x"*32)]:
            self.assertEqual(c.get("/posts", headers={"Authorization": "Bearer "+token}).status_code, 401)
        self.assertEqual(c.post("/logout", headers=auth).status_code, 200)
        self.assertEqual(c.get("/posts", headers=auth).status_code, 401)

    def test_ownership(self):
        c = self.client
        a, b = self.member("Ana"), self.member("Ben")
        self.assertEqual(c.post("/posts", headers=b, json=dict(self.post, author_id=1)).status_code, 422)
        path = "/posts/" + str(c.post("/posts", headers=a, json=self.post).json()["id"])
        self.assertEqual(c.put(path, headers=b, json=self.post).status_code, 403)
        self.assertEqual(c.delete(path, headers=b).status_code, 403)
        for expected in [True, False, True]:
            self.assertEqual(c.post(path+"/like", headers=b).json()["liked"], expected)
        self.assertEqual(c.put(path, headers=a, json=dict(self.post, content="Updated")).status_code, 200)
        self.assertEqual(c.put("/me", headers=b, json={"bio":"Hello"}).json()["bio"], "Hello")
        self.assertEqual(c.post(path+"/comments", headers=b, json={"content":"Hi"}).status_code, 201)
        row = c.get("/posts", headers=b).json()["posts"][0]
        self.assertEqual(row["comments"][0]["text"], "Hi")
        self.assertEqual((row["content"], row["author"], row["likes"], row["mine"]), ("Updated", "Ana", 1, False))
        self.assertEqual(c.delete(path, headers=a).status_code, 200)
        self.assertEqual(c.get("/posts", headers=b).json()["posts"], [])

    def test_profile(self):
        c = self.client
        a, b = self.member("Ana"), self.member("Ben")
        self.assertEqual(c.get("/me").status_code, 401)
        self.assertEqual(c.put("/me", headers=a, json={"bio": "Hi", "user_id": 2}).status_code, 422)
        c.put("/me", headers=a, json={"bio": "Hi"})
        self.assertEqual(c.get("/me", headers=a).json()["bio"], "Hi")
        self.assertEqual(c.get("/me", headers=b).json()["bio"], "")
        self.assertNotIn("password", c.get("/me", headers=a).json())

    def test_pages(self):
        for path in ["/", "/pages/signup.html", "/pages/feed.html", "/src/js/main.js", "/src/css/style.css", "/docs", "/openapi.json"]:
            self.assertEqual(self.client.get(path).status_code, 200)
        self.assertEqual(self.client.get("/database.db").status_code, 404)
