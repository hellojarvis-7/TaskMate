document.addEventListener('DOMContentLoaded', function () {
    const notificationCount = document.getElementById('notification-count');
    const notificationList = document.getElementById('notification-list');

    if (!notificationCount || !notificationList) return;

    let knownNotificationIds = null;
    let audioContext = null;
    let soundMuted = false;

const soundToggle = document.getElementById(
    'notification-sound-toggle'
);

if (soundToggle) {
    soundToggle.addEventListener('click', function (event) {
        event.stopPropagation();

        soundMuted = !soundMuted;

        soundToggle.innerHTML = soundMuted
            ? '<i class="fa-solid fa-volume-xmark"></i> Unmute'
            : '<i class="fa-solid fa-volume-high"></i> Mute';
    });
}

    // Enable notification sound after the user interacts with the page.
    document.addEventListener('click', function () {
        const AudioContextClass =
            window.AudioContext || window.webkitAudioContext;

        if (AudioContextClass && !audioContext) {
            audioContext = new AudioContextClass();
        }

        if (audioContext && audioContext.state === 'suspended') {
            audioContext.resume();
        }
    }, { once: true });

    function playNotificationSound() {
    if (soundMuted || !audioContext || audioContext.state !== 'running') return;

        const oscillator = audioContext.createOscillator();
        const gain = audioContext.createGain();

        oscillator.connect(gain);
        gain.connect(audioContext.destination);

        oscillator.frequency.value = 880;
        gain.gain.setValueAtTime(0.15, audioContext.currentTime);
        gain.gain.exponentialRampToValueAtTime(
            0.001,
            audioContext.currentTime + 0.4
        );

        oscillator.start();
        oscillator.stop(audioContext.currentTime + 0.4);
    }

    function getCookie(name) {
        const cookies = document.cookie.split(';');

        for (let cookie of cookies) {
            cookie = cookie.trim();

            if (cookie.startsWith(name + '=')) {
                return decodeURIComponent(cookie.substring(name.length + 1));
            }
        }

        return '';
    }

    function loadNotifications() {
        fetch('/notifications/', {
            headers: { 'X-Requested-With': 'XMLHttpRequest' }
        })
        .then(response => {
            if (!response.ok) throw new Error('Could not load notifications');
            return response.json();
        })
        .then(data => {
            notificationCount.textContent = data.unread_count;

            notificationCount.classList.toggle(
                'd-none',
                data.unread_count === 0
            );

            const currentIds = data.notifications.map(item => item.id);

            if (knownNotificationIds !== null) {
                const hasNewNotification = currentIds.some(
                    id => !knownNotificationIds.includes(id)
                );

                if (hasNewNotification) {
                    playNotificationSound();
                }
            }

            knownNotificationIds = currentIds;

            notificationList.replaceChildren();

            if (data.notifications.length === 0) {
                notificationList.textContent = 'No notifications yet.';
                notificationList.className =
                    'text-muted small text-center p-3';
                return;
            }

            data.notifications.forEach(notification => {
                const item = document.createElement('div');
                item.className = 'border-bottom p-2';

                if (!notification.is_read) {
                    item.classList.add('bg-light');
                }

                const title = document.createElement('strong');
                title.textContent = notification.title;

                const message = document.createElement('p');
                message.className = 'small mb-1';
                message.textContent = notification.message;

                const date = document.createElement('small');
                date.className = 'text-muted';
                date.textContent = notification.created_at;

                item.append(title, message, date);

                item.addEventListener('click', function () {
                    fetch(`/notifications/${notification.id}/read/`, {
                        method: 'POST',
                        headers: {
                            'X-CSRFToken': getCookie('csrftoken'),
                            'X-Requested-With': 'XMLHttpRequest'
                        }
                    }).then(() => {
                        if (notification.link) {
                            window.location.href = notification.link;
                        } else {
                            loadNotifications();
                        }
                    });
                });

                item.style.cursor = 'pointer';
                notificationList.appendChild(item);
            });
        })
        .catch(error => {
            console.error('Notification error:', error);
        });
    }

    loadNotifications();

    // Check for new notifications every 10 seconds.
    setInterval(loadNotifications, 10000);
});