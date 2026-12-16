(() => {
    // Show the required marker from the same HTML constraint used by validation.
    document.querySelectorAll('input[required],select[required],textarea[required]').forEach((field) => {
        if (field.type === 'hidden' || field.disabled) return;
        const legend = field.type === 'radio' ? field.closest('fieldset')?.querySelector('legend') : null;
        const label = legend || field.labels?.[0] || field.closest('label');
        if (!label || label.querySelector('.field-required')) return;
        const marker = document.createElement('span');
        marker.className = 'field-required';
        marker.setAttribute('aria-hidden', 'true');
        marker.textContent = '*';
        const accessible = document.createElement('span');
        accessible.className = 'visually-hidden';
        accessible.textContent = ' (required)';
        label.append(marker, accessible);
    });
    document.querySelectorAll('form[method="post" i]').forEach((form) => {
        const required = form.querySelectorAll('input[required]:not([type="hidden"]),select[required],textarea[required]');
        if (required.length >= 3 && !form.querySelector('.ui-required-note')) {
            const note = document.createElement('p');
            note.className = 'ui-required-note';
            note.textContent = 'Fields marked with * are required.';
            form.prepend(note);
        }
        form.addEventListener('submit', (event) => {
            if (form.dataset.uiSubmitting === 'true') {
                event.preventDefault();
                return;
            }
            form.dataset.uiSubmitting = 'true';
            form.setAttribute('aria-busy', 'true');
            const announcement = document.createElement('span');
            announcement.className = 'visually-hidden';
            announcement.setAttribute('role', 'status');
            announcement.textContent = 'Submitting your form.';
            form.append(announcement);
            const submitter = event.submitter;
            if (submitter?.name) {
                const preserved = document.createElement('input');
                preserved.type = 'hidden';
                preserved.name = submitter.name;
                preserved.value = submitter.value;
                form.append(preserved);
            }
            form.querySelectorAll('button[type="submit"],input[type="submit"],input[type="image"]').forEach((button) => {
                button.disabled = true;
                if (button === submitter) {
                    if (button instanceof HTMLInputElement) button.value = 'Submitting…';
                    else {
                        const label = document.createElement('span');
                        label.textContent = 'Submitting…';
                        button.replaceChildren(label);
                        button.classList.add('ui-submitting');
                    }
                }
            });
        });
    });
    const main = document.querySelector('main');
    if (!main) return;
    main.id ||= 'main';
    if (!document.querySelector('.skip-link')) {
        const skip = document.createElement('a'); skip.className = 'skip-link'; skip.href = '#' + main.id; skip.textContent = 'Skip to content'; document.body.prepend(skip);
    }
    const errors = [...main.querySelectorAll('[role="alert"]')].filter((el) => {
        return !el.hidden
            && el.textContent.trim()
            && el.dataset.errorSummary !== 'skip'
            && !el.classList.contains('ui-error-summary')
            && !el.closest('.ui-error-summary');
    });
    if (errors.length && !main.querySelector('.ui-error-summary')) {
        const summary = document.createElement('section'); summary.className = 'ui-error-summary'; summary.tabIndex = -1;
        const heading = document.createElement('h2'); heading.textContent = 'Please check the following'; summary.append(heading);
        const list = document.createElement('ul');
        errors.forEach((error, i) => {
            error.id ||= 'ui-error-' + i;
            const container = error.parentElement;
            const fields = container.matches('form, main') ? [] : [...container.querySelectorAll('input:not([type="hidden"]),select,textarea')];
            const field = fields.length === 1 ? fields[0] : null;
            const item = document.createElement('li');
            if (field && field.id) {
                field.setAttribute('aria-invalid', 'true');
                const descriptions = new Set((field.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean)); descriptions.add(error.id); field.setAttribute('aria-describedby', [...descriptions].join(' '));
                const link = document.createElement('a'); link.href = '#' + field.id; link.textContent = error.textContent.trim(); link.addEventListener('click', () => field.focus()); item.append(link);
            } else { item.textContent = error.textContent.trim(); }
            list.append(item);
        });
        summary.append(list); main.prepend(summary); summary.focus();
    }
    const status = [...main.querySelectorAll('[role="status"]')].find(el => !el.hidden && el.textContent.trim());
    const steps = {
        '/customer/request/': ['/customer/requests/', 'View requests & quotations'],
        '/customer/styles/': ['/customer/request/', 'Use a style in a request'],
        '/customer/feedback/': ['/customer/orders/', 'Return to my orders'],
        '/tailor/profile/': ['/tailor/services/', 'Manage services'],
        '/tailor/services/': ['/tailor/requests/', 'View incoming requests'],
        '/tailor/requests/': ['/tailor/requests/', 'View all incoming requests']
    };
    let step = steps[location.pathname];
    if (location.pathname === '/customer/requests/' && new URLSearchParams(location.search).get('updated') === 'accepted') step = ['/customer/orders/', 'View my orders'];
    if (status && step) {
        const wrapper = document.createElement('div'); wrapper.className = 'ui-next-step';
        const link = document.createElement('a'); link.className = 'ui-secondary-action'; link.href = step[0]; link.textContent = step[1]; wrapper.append(link); status.after(wrapper);
    }
    if (status && !errors.length && !main.querySelector('.auth-success')) { status.tabIndex = -1; status.focus({preventScroll:true}); }
})();
