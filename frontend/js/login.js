document.addEventListener('DOMContentLoaded', () => {
    // already logged in: go to home (an expired token sends back here, after the session is cleared)
    if (localStorage.getItem('token')) {
        window.location.href = 'index.html';
        return;
    }

    const loginForm = document.getElementById('login-form');

    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();

            const username = document.getElementById('login-username').value.trim();
            const password = document.getElementById('login-password').value;
            const errorMsg = document.getElementById('login-error');

            errorMsg.textContent = '';

            try {
                const data = await fetchAPI('/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ username, password })
                });
                saveSession(data);
                window.location.href = 'index.html';
            } catch (error) {
                errorMsg.textContent = error.message || "Wrong username or password";
            }
        });
    }

    const registerForm = document.getElementById('register-form');

    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();

            const username = document.getElementById('register-username').value.trim();
            const password = document.getElementById('register-password').value;
            const errorMsg = document.getElementById('register-error');

            errorMsg.textContent = '';

            try {
                // POST /users creates the account and already returns the token.
                // No profile_picture: the API has no upload endpoint (see the note in login.html).
                const data = await fetchAPI('/users', {
                    method: 'POST',
                    body: JSON.stringify({ username, password })
                });
                saveSession(data);
                window.location.href = 'index.html';
            } catch (error) {
                errorMsg.textContent = error.message;
            }
        });
    }
});
