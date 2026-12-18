document.addEventListener('DOMContentLoaded', function () {
    const toggle = document.getElementById('admin-notification-toggle');
    const menu = document.getElementById('admin-notification-menu');
    const count = document.getElementById('admin-notification-count');
    const list = document.getElementById('admin-notification-list');
    const status = document.getElementById('admin-notification-status');

    if (!toggle || !menu || !count || !list || !status) return;

    function setMenuOpen(isOpen) {
        menu.hidden = !isOpen;
        toggle.setAttribute('aria-expanded', String(isOpen));
    }

    function getCookie(name) {
        const cookie = document.cookie
            .split(';')
            .map(item => item.trim())
            .find(item => item.startsWith(name + '='));

        return cookie ? decodeURIComponent(cookie.slice(name.length + 1)) : '';
    }

    function showEmptyMessage(message, isError) {
        list.replaceChildren();
        const empty = document.createElement('p');
        empty.className = 'ks-admin-notification-empty';
        empty.textContent = message;
        if (isError) empty.setAttribute('role', 'alert');
        list.appendChild(empty);
    }

    function addNotification(notification) {
        const item = document.createElement('button');
        item.type = 'button';
        item.className = 'ks-admin-notification-item ' +
            (notification.is_read ? 'is-read' : 'is-unread');
        item.setAttribute('role', 'listitem');
        item.setAttribute(
            'aria-label',
            (notification.is_read ? 'Read' : 'Unread') +
                ' notification: ' + notification.title
        );

        const title = document.createElement('strong');
        title.className = 'ks-admin-notification-title';
        title.textContent = notification.title;

        const message = document.createElement('p');
        message.className = 'ks-admin-notification-message';
        message.textContent = notification.message;

        const date = document.createElement('small');
        date.className = 'ks-admin-notification-date';
        date.textContent = notification.created_at;

        const state = document.createElement('span');
        state.className = 'ks-admin-notification-state';
        state.textContent = notification.is_read ? 'Read' : 'Unread';

        item.append(title, message, date, state);
        item.addEventListener('click', function () {
            fetch('/notifications/' + notification.id + '/read/', {
                method: 'POST',
                headers: {
                    'X-CSRFToken': getCookie('csrftoken'),
                    'X-Requested-With': 'XMLHttpRequest'
                }
            })
                .then(function (response) {
                    if (!response.ok) throw new Error('Could not mark notification as read.');
                    if (notification.link) {
                        const destination = new URL(notification.link, window.location.origin);
                        if (destination.origin === window.location.origin) {
                            window.location.assign(destination.href);
                            return;
                        }
                    }
                    loadNotifications();
                })
                .catch(function (error) {
                    status.textContent = error.message;
                });
        });

        list.appendChild(item);
    }

    function loadNotifications() {
        fetch('/notifications/', {
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        })
            .then(function (response) {
                if (!response.ok) throw new Error('Could not load notifications.');
                return response.json();
            })
            .then(function (data) {
                if (
                    !data ||
                    !Number.isSafeInteger(data.unread_count) ||
                    data.unread_count < 0 ||
                    !Array.isArray(data.notifications)
                ) {
                    throw new Error('The notification response is invalid.');
                }

                count.textContent = data.unread_count > 99
                    ? '99+'
                    : String(data.unread_count);
                count.hidden = data.unread_count === 0;
                toggle.setAttribute(
                    'aria-label',
                    data.unread_count === 1
                        ? 'Notifications, 1 unread'
                        : 'Notifications, ' + data.unread_count + ' unread'
                );
                status.textContent = data.unread_count === 0
                    ? 'No unread notifications'
                    : data.unread_count + ' unread';
                list.replaceChildren();

                if (data.notifications.length === 0) {
                    showEmptyMessage('No notifications yet.', false);
                    return;
                }

                data.notifications.forEach(addNotification);
            })
            .catch(function (error) {
                status.textContent = 'Notifications unavailable.';
                showEmptyMessage(error.message + ' Please try again shortly.', true);
                console.error('Admin notification error:', error);
            });
    }

    toggle.addEventListener('click', function () {
        setMenuOpen(menu.hidden);
    });

    document.addEventListener('click', function (event) {
        if (!menu.contains(event.target) && !toggle.contains(event.target)) {
            setMenuOpen(false);
        }
    });

    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && !menu.hidden) {
            setMenuOpen(false);
            toggle.focus();
        }
    });

    loadNotifications();
    window.setInterval(loadNotifications, 10000);
});
