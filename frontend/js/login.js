document.addEventListener('DOMContentLoaded', () => {
    const loginForm = document.getElementById('login-form');
    
    if (loginForm) {
        loginForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const username = document.getElementById('login-username').value;
            const password = document.getElementById('login-password').value;
            const errorMsg = document.getElementById('login-error');

            errorMsg.textContent = '';

            try {
                const data = await fetchAPI('/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ username, password })
                });

                localStorage.setItem('token', data.token);
                localStorage.setItem('user_id', data.user_id);
                localStorage.setItem('username', data.username);
                
                window.location.href = 'index.html'; 

            } catch (error) {
                errorMsg.textContent = "Wrong username or password";
            }
        });
    }

    const registerForm = document.getElementById('register-form');
    
    if (registerForm) {
        registerForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const username = document.getElementById('register-username').value;
            const password = document.getElementById('register-password').value;
            const errorMsg = document.getElementById('register-error');
            const profilePicture = "avatars/default.png"; 

            errorMsg.textContent = ''; 

            try {
                await fetchAPI('/users', {
                    method: 'POST',
                    body: JSON.stringify({ 
                        username: username, 
                        password: password,
                        profile_picture: profilePicture
                    })
                });

                const loginData = await fetchAPI('/auth/login', {
                    method: 'POST',
                    body: JSON.stringify({ username, password })
                });

                localStorage.setItem('token', loginData.token);
                localStorage.setItem('user_id', loginData.user_id);
                localStorage.setItem('username', loginData.username);
                
                window.location.href = 'index.html'; 

            } catch (error) {
                errorMsg.textContent = error.message || "Username already taken";
            }
        });
    }
});