# HAVEN | Web Development Finals

The FastAPI backend serves the original midterm pages at / and provides an interactive API at /docs. Open the site through FastAPI. Register a new account. Old browser accounts are not migrated. The forms use fetch and keep the JWT in sessionStorage for the current tab. On the feed or your profile, choose **Edit** under your own post, change the text and select **Save** or **Cancel**. Choose **Delete** and confirm to remove a post and its replies and likes. Other members can like and reply, but only the author can edit or delete a post. Use fictional data for the prototype.

## Run locally

Open PowerShell in the project folder. Run `python --version` to check that Python is available. This project was tested with Python 3.12. If the `python` command is unavailable, open a terminal with Python on PATH, such as Anaconda Prompt.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app:app
```

Once setup is complete, start HAVEN again with just the last command.

Open [Swagger UI](http://127.0.0.1:8000/docs) or the [HAVEN site](http://127.0.0.1:8000/). Stop the server with Ctrl+C.

## Test manually with Postman

Keep FastAPI running. Sign in to [HAVEN](http://127.0.0.1:8000/) and publish a test post such as **Hello HAVEN!**. You will look for that same message in Postman.

### 1. Log in and get your access token

1. In Postman, open a new HTTP request and select **POST**.
2. Enter `http://127.0.0.1:8000/login`.
3. Select **Body > raw > JSON**.
4. Paste the example below. Replace `ana` with your HAVEN username and `Sample123!` with your test account password. Keep the field names `name` and `password`.
5. Click **Send**.

```json
{
  "name": "ana",
  "password": "Sample123!"
}
```

A successful login returns **200 OK**. Here is an example response with the token shortened for display.

```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIs...",
  "token_type": "bearer",
  "user": {
    "username": "ana",
    "displayName": "Ana",
    "bio": ""
  }
}
```

**Copy the entire value of `access_token` from your own response.** It usually starts with `eyJ`. Leave out the quotation marks. The shortened example above will not work.

The access token is a temporary pass called a JSON Web Token (JWT). It lets HAVEN recognize your account without asking for your password on every request. It expires after one hour. Keep it private and hide it in screenshots.

### 2. View your posts

1. Open a new request tab and select **GET**.
2. Enter `http://127.0.0.1:8000/posts`.
3. Open **Authorization** and select **Bearer Token** under **Auth Type**.
4. Paste your access token into **Token**. Postman adds the word `Bearer` automatically.
5. Leave **Body** empty and click **Send**.

Look for **200 OK** and the message you published. This example shows selected fields from the response.

```json
{
  "name": "ana",
  "posts": [
    {
      "id": 1,
      "author": "Ana",
      "content": "Hello HAVEN!",
      "mine": true,
      "likes": 0,
      "comments": []
    }
  ]
}
```

The feed includes posts from other members. **`"mine": true`** means the post belongs to the account that supplied the token. Note your test post's actual `id` for step 4.

### 3. Check which account you are using

In the same GET tab, change the URL to `http://127.0.0.1:8000/me`. Keep the same Bearer Token and click **Send**. Check the returned username, display name and bio. HAVEN leaves the password out of the response.

### 4. Demonstrate authentication and authorization

- **Authentication (401).** Send GET `http://127.0.0.1:8000/posts` with **Authorization > No Auth**. Expect **401 Unauthorized** because HAVEN cannot identify the caller. If you get 401 unexpectedly, log in again and paste the fresh token into the GET request.
- **Authorization (403).** Register a second test account and repeat step 1 with its credentials. Use the second account's Bearer Token to send DELETE `http://127.0.0.1:8000/posts/{post_id}`. Replace `{post_id}` with the first account's test post ID. Expect **403 Forbidden** because only the author can delete that post. Send GET `/posts` again to confirm the post is still there.

## Manual demonstration in Swagger

1. Expand POST /register, select **Try it out**, paste the following JSON and click **Execute**. Repeat with a second username such as ben.

   ```json
   {"name":"ana","password":"Sample123!"}
   ```

2. Send the same JSON to POST /login. Copy the access_token value without quotes. Select **Authorize**, paste only the token, then confirm. Swagger adds the Bearer prefix.
3. Create a post with POST /posts using `{"content":"Hello HAVEN"}`. Record the returned id. GET /posts shows the post with mine set to true.
4. Log in as ben. In **Authorize**, clear the previous token and enter Ben's token. GET /posts now shows mine as false. Ben can like the post or reply. PUT and DELETE on Ana's post return 403.
5. Switch back to Ana's token. PUT /posts/{post_id} with `{"content":"Updated"}` succeeds. DELETE removes the post and its replies and likes.
6. Call POST /logout. Reusing that token on GET /me returns 401. Clearing Swagger's token alone only removes it from Swagger.

## API reference

| Method and path | Purpose |
| --- | --- |
| POST /register | Create a unique username with an optional display_name and a password of at least eight characters |
| POST /login | Verify the password and issue a one-hour JWT |
| POST /logout | Revoke the current session |
| GET /me | Read the signed-in user's profile |
| PUT /me | Update only your bio with {"bio":"Hello"} |
| GET /posts | List member posts, comments and likes |
| POST /posts | Publish content with an optional tag |
| PUT or DELETE /posts/{post_id} | Edit content or delete your own post |
| POST /posts/{post_id}/like | Add or remove your like |
| POST /posts/{post_id}/comments | Reply with {"content":"Hi"} |

The API requires a valid token for profile, post and logout requests. Tags are labels only. They do not enforce privacy or expiration.

## How the code works

- app.py handles requests. The server takes the author's ID from the session and checks ownership before edits and deletions.
- auth.py hashes passwords with Argon2 and verifies JWT signatures, expiration and active sessions. By default a fresh signing key is generated at startup, so restarting requires another login.
- database.py creates database.db automatically and supplies one SQLModel session per request.
- models.py defines Users, LoginSession, Post, PostLike and Comment. Each post has one author. Each like links one user to one post.
- test.py runs against an in-memory SQLite database. Run `.\.venv\Scripts\python.exe -m unittest -v test` to check registration, token handling, ownership, profiles and page access.

The structure follows the SQLModel survey activity and the FastAPI authentication example in Fernandez_HASH.
