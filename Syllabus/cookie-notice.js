(() => {
    const notice = document.getElementById('cookie-notice');
    const dismissButton = document.getElementById('cookie-notice-dismiss');

    if (!notice || !dismissButton) return;

    const preferenceKey = 'cookie-notice-dismissed';

    try {
        if (localStorage.getItem(preferenceKey) === 'true') {
            notice.hidden = true;
            return;
        }
    } catch (error) {
        console.warn('Unable to read the cookie notice preference.', error);
    }

    dismissButton.addEventListener('click', () => {
        notice.hidden = true;
        try {
            localStorage.setItem(preferenceKey, 'true');
        } catch (error) {
            console.warn('Unable to save the cookie notice preference.', error);
        }
    });
})();
