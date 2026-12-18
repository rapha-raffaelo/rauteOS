(() => {
  const deck = document.querySelector('.s-deck');
  if (!deck) return;
  const cards = [...deck.children];
  const desktop = matchMedia('(min-width: 1001px)');
  let pending;
  function select(card) {
    for (const item of cards) item.open = item === card;
  }
  function fromHash() {
    const match = cards.find(card => card.id === location.hash.slice(1));
    if (match) select(match);
    else if (!location.hash && !desktop.matches) select(null);
  }
  fromHash();
  window.addEventListener('hashchange', fromHash);
  desktop.addEventListener('change', () => {
    if (desktop.matches && !cards.some(item => item.open)) select(cards[0]);
  });
  for (const card of cards) {
    const tab = card.querySelector('summary');
    tab.addEventListener('pointerenter', event => {
      if (event.pointerType !== 'mouse' || !desktop.matches || card.open) return;
      if (deck.querySelector('.s-deck-body :focus-visible')) return;
      pending = setTimeout(() => select(card), 180);
    });
    tab.addEventListener('pointerleave', () => clearTimeout(pending));
    tab.addEventListener('click', event => {
      clearTimeout(pending);
      event.preventDefault();
      const next = card.open && !desktop.matches ? null : card;
      select(next);
      const url = new URL(location.href);
      url.hash = next?.id || '';
      history.replaceState(history.state, '', url);
      if (next && !desktop.matches) card.scrollIntoView({block:'start'});
    });
  }
})();
