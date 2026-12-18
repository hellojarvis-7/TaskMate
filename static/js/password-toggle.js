(function () {
    const eyeIcon = '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" stroke="currentColor" stroke-width="1.8"/><circle cx="12" cy="12" r="3" stroke="currentColor" stroke-width="1.8"/></svg>';
    const eyeOffIcon = '<svg viewBox="0 0 24 24" fill="none" aria-hidden="true"><path d="M3 3l18 18M10.6 5.2A10.7 10.7 0 0 1 12 5c6.4 0 10 7 10 7a14.8 14.8 0 0 1-3.1 3.8M6.2 6.2C3.5 8 2 12 2 12s3.6 7 10 7c1.5 0 2.8-.4 4-1" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';

    function addPasswordToggles() {
        document.querySelectorAll('input[type="password"]').forEach(function (input) {
            if (input.dataset.passwordToggle === 'true') return;

            const wrapper = document.createElement('span');
            wrapper.className = 'ks-password-toggle-wrap';
            input.parentNode.insertBefore(wrapper, input);
            wrapper.appendChild(input);

            const button = document.createElement('button');
            button.className = 'ks-password-toggle';
            button.type = 'button';
            button.title = 'Show password';
            button.setAttribute('aria-label', 'Show password');
            button.setAttribute('aria-pressed', 'false');
            button.innerHTML = eyeIcon;
            button.addEventListener('click', function () {
                const showPassword = input.type === 'password';
                input.type = showPassword ? 'text' : 'password';
                button.title = showPassword ? 'Hide password' : 'Show password';
                button.setAttribute(
                    'aria-label',
                    showPassword ? 'Hide password' : 'Show password'
                );
                button.setAttribute('aria-pressed', String(showPassword));
                button.innerHTML = showPassword ? eyeOffIcon : eyeIcon;
            });
            wrapper.appendChild(button);
            input.dataset.passwordToggle = 'true';
        });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', addPasswordToggles, { once: true });
    } else {
        addPasswordToggles();
    }
})();
