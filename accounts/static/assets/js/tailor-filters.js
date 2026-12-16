const tailorSearchForm = document.querySelector('form.tailor-search');
tailorSearchForm?.addEventListener('change', (event) => {
    if (event.target.matches('select[name="service"], select[name="city"], select[name="sort"]')) {
        tailorSearchForm.requestSubmit();
    }
});
