// keeps the login in this tab. FastAPI checks the token on every protected request.

function getCurrentUser() {
  return JSON.parse(sessionStorage.getItem('havenUser'));
}

function clearLogin() {
  sessionStorage.removeItem('havenToken');
  sessionStorage.removeItem('havenUser');
}

async function request(path, method = 'GET', data) {
  const headers = { 'Content-Type': 'application/json' };
  const token = sessionStorage.getItem('havenToken');
  if (token) headers.Authorization = 'Bearer ' + token;
  try {
    const response = await fetch(path, { method, headers, body: JSON.stringify(data), cache: 'no-store' });
    const result = await response.json();
    if (response.ok) return result;
    if (response.status === 401 && path !== '/login') {
      clearLogin();
      location.replace('/pages/login.html');
    } else {
      alert(typeof result.detail === 'string' ? result.detail : 'Please check your input and try again.');
    }
  } catch {
    alert('Cannot reach HAVEN. Open the site through the FastAPI server.');
  }
  return null;
}

async function loginUser(name, password) {
  const result = await request('/login', 'POST', { name, password });
  if (!result) return false;
  sessionStorage.setItem('havenToken', result.access_token);
  sessionStorage.setItem('havenUser', JSON.stringify(result.user));
  return true;
}

async function registerUser(display_name, name, password) {
  const created = await request('/register', 'POST', { display_name, name, password });
  return created && loginUser(name, password);
}

async function logoutUser() {
  await request('/logout', 'POST');
  clearLogin();
  location.replace('/pages/login.html');
}

async function readPosts() {
  const result = await request('/posts');
  return result ? result.posts.map(post => ({
    ...post,
    timestamp: new Date(post.created * 1000).toLocaleString(),
  })) : [];
}

// Both pages use the API's ownership flag. FastAPI checks ownership again on save and delete.
function postBody(post) {
  const text = `<div class="post-content" id="text-${post.id}">${escapeText(post.content)}</div>`;
  if (!post.mine) return text;
  return `${text}
    <div id="actions-${post.id}" class="form-group">
      <button type="button" class="btn btn-secondary btn-sm" onclick="editPost(${post.id}, true)">Edit</button>
      <button type="button" class="btn btn-danger btn-sm" onclick="deletePost(${post.id})">Delete</button>
    </div>
    <form id="edit-${post.id}" class="form-group" hidden onsubmit="savePost(event, ${post.id})">
      <textarea name="content" aria-label="Edit post" rows="3" maxlength="2000" required></textarea>
      <button type="submit" class="btn btn-primary btn-sm">Save</button>
      <button type="button" class="btn btn-secondary btn-sm" onclick="editPost(${post.id}, false)">Cancel</button>
    </form>`;
}

function editPost(id, editing) {
  const text = document.getElementById('text-' + id);
  const form = document.getElementById('edit-' + id);
  text.hidden = editing;
  document.getElementById('actions-' + id).hidden = editing;
  form.hidden = !editing;
  if (editing) {
    const input = form.elements.namedItem('content');
    input.value = text.textContent;
    input.focus();
  }
}

function refreshPosts() {
  return document.getElementById('feed-container') ? renderFeed() : renderProfile();
}

async function savePost(event, id) {
  event.preventDefault();
  const content = event.currentTarget.elements.namedItem('content').value.trim();
  if (!content) return alert('Please enter some text.');
  if (await request('/posts/' + id, 'PUT', { content })) await refreshPosts();
}

async function deletePost(id) {
  if (!confirm('Delete this post and all its replies and likes? This cannot be undone.')) return;
  if (await request('/posts/' + id, 'DELETE')) await refreshPosts();
}

async function togglePostLike(id) {
  if (await request('/posts/' + id + '/like', 'POST')) renderFeed();
}

async function renderFeed() {
  const feedContainer = document.getElementById('feed-container');
  if (!feedContainer) return;

  const posts = await readPosts();

  if (posts.length === 0) {
    feedContainer.innerHTML = '<div class="box"><p>No posts yet.</p></div>';
    return;
  }

  let html = '';
  for (let i = 0; i < posts.length; i++) {
    const post = posts[i];
    const isLiked = post.liked;

    // Build comments list
    let commentsHtml = '';
    if (post.comments && post.comments.length > 0) {
      for (let j = 0; j < post.comments.length; j++) {
        const c = post.comments[j];
        commentsHtml += `
          <div class="comment-row">
            <span class="comment-author">${escapeText(c.author)}:</span> 
            <span>${escapeText(c.text)}</span>
          </div>
        `;
      }
    }

    html += `
      <div class="post-item" id="post-${post.id}">
        <div class="post-header">
          <div>
            <span class="post-author">${escapeText(post.author)}</span> 
            <span class="post-meta">(@${escapeText(post.username)} • ${post.timestamp})</span>
          </div>

        </div>

        ${postBody(post)}

        <div class="post-actions">
          <button type="button" class="btn btn-secondary btn-sm" onclick="togglePostLike(${post.id})">
            ${isLiked ? '❤️ Liked' : '🤍 Like'} (${post.likes || 0})
          </button>
        </div>

        <div class="comment-section">
          <div class="comment-list">
            ${commentsHtml}
          </div>
          <form class="comment-form" onsubmit="handleCommentForm(event, ${post.id})">
            <input type="text" id="comment-input-${post.id}" placeholder="Write a reply..." required>
            <button type="submit" class="btn btn-primary btn-sm">Reply</button>
          </form>
        </div>
      </div>
    `;
  }

  feedContainer.innerHTML = html;
}

// 10. Comment Form Event Handler
async function handleCommentForm(event, postId) {
  event.preventDefault();
  const input = document.getElementById(`comment-input-${postId}`);
  if (input) {
    const saved = await request('/posts/' + postId + '/comments', 'POST', { content: input.value });
    if (saved) renderFeed();
  }
}

// 11. Profile Page Renderer
async function renderProfile() {
  const currentUser = await request('/me');
  if (!currentUser) {
    alert('Please log in first.');
    document.location.href = 'login.html';
    return;
  }

  sessionStorage.setItem('havenUser', JSON.stringify(currentUser));
  const nameEl = document.getElementById('profile-name');
  const userEl = document.getElementById('profile-handle');
  const bioEl = document.getElementById('profile-bio');
  const postCountEl = document.getElementById('profile-post-count');
  const postsListEl = document.getElementById('profile-posts-list');

  if (nameEl) nameEl.textContent = currentUser.displayName || currentUser.username;
  if (userEl) userEl.textContent = '@' + currentUser.username;
  if (bioEl) bioEl.textContent = currentUser.bio || 'No bio yet.';

  // Find posts by this user
  const allPosts = await readPosts();
  const myPosts = allPosts.filter(p => p.mine);

  if (postCountEl) postCountEl.textContent = myPosts.length;

  if (postsListEl) {
    if (myPosts.length === 0) {
      postsListEl.innerHTML = '<p>You have not created any posts yet.</p>';
    } else {
      let listHtml = '';
      for (let i = 0; i < myPosts.length; i++) {
        const p = myPosts[i];
        listHtml += `
          <div class="post-item">
            <div class="post-header">
              <span class="post-meta">${p.timestamp}</span>

            </div>
            ${postBody(p)}
            <span class="post-meta">Likes: ${p.likes || 0} | Comments: ${(p.comments || []).length}</span>
          </div>
        `;
      }
      postsListEl.innerHTML = listHtml;
    }
  }
}

function updateNavbar() {
  const currentUser = getCurrentUser();
  const navContainer = document.getElementById('auth-nav-items');
  if (!navContainer) return;

  const isPages = window.location.pathname.includes('/pages/');
  const prefix = isPages ? '' : 'pages/';

  if (currentUser) {
    navContainer.innerHTML = `
      <span class="nav-user">User: @${escapeText(currentUser.username)}</span>
      <a href="${prefix}profile.html" class="btn btn-secondary btn-sm">Profile</a>
      <button type="button" class="btn btn-secondary btn-sm" onclick="logoutUser()">Logout</button>
    `;
  } else {
    navContainer.innerHTML = `
      <a href="${prefix}login.html" class="btn btn-secondary btn-sm">Login</a>
      <a href="${prefix}signup.html" class="btn btn-primary btn-sm">Sign Up</a>
    `;
  }
}

// 14. Simple string sanitizer
function escapeText(text) {
  if (!text) return '';
  return String(text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

// Run when DOM loads
document.addEventListener('DOMContentLoaded', function () {
  updateNavbar();
});
