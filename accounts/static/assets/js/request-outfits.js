(() => {
    const container = document.getElementById('extra-outfits');
    const template = document.getElementById('outfit-template');
    const add = document.getElementById('add-outfit');
    if (!container || !template || !add) return;

    let key = container.children.length;
    const refresh = () => {
        add.disabled = container.children.length >= 9;
        [...container.children].forEach((outfit, index) => {
            outfit.querySelector('legend').textContent = 'Outfit ' + (index + 2);
        });
    };
    add.hidden = false;
    add.addEventListener('click', () => {
        const row = template.content.firstElementChild.cloneNode(true);
        row.querySelectorAll('[name]').forEach(field => {
            field.name = field.name.replace('__KEY__', String(key));
        });
        key++;
        container.append(row);
        refresh();
        row.querySelector('select').focus();
    });
    container.addEventListener('click', event => {
        const remove = event.target.closest('[data-remove-outfit]');
        if (!remove) return;
        remove.closest('[data-outfit]').remove();
        refresh();
        add.focus();
    });
    refresh();
})();
