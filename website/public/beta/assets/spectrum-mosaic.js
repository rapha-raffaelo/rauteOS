(() => {
  const controls = [...document.querySelectorAll('[data-mosaic-control]')];
  if (!controls.length) return;

  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const english = document.documentElement?.lang === 'en';
  const staticLabel = english ? 'The asymmetric raute+kopf plus' : 'Das versetzte raute+kopf-Plus';
  const columns = 21, rows = 18;
  const palette = ['#ff8b50', '#ff8974', '#ff65b7', '#f5e72d', '#bddf69', '#87d395', '#44ccb6', '#18bdd0'];

  // Horizontal sections of a right-facing profile: y, left edge, right edge,
  // then the number of facets between this section and the next one.
  const profile = [
    [0, 9.1, 10.95, 5],
    [0.26, 8.15, 12.1, 8],
    [0.72, 7.22, 13.04, 11],
    [1.32, 6.52, 13.77, 13],
    [2.02, 6.02, 14.21, 15],
    [2.8, 5.69, 14.48, 16],
    [3.6, 5.52, 14.72, 16],
    [4.25, 5.5, 14.78, 16],
    [4.82, 5.56, 14.5, 16],
    [5.44, 5.68, 14.84, 16],
    [6.15, 5.93, 15.4, 17],
    [6.68, 6.23, 15.84, 16],
    [6.91, 6.38, 15.78, 15],
    [7.16, 6.58, 14.94, 14],
    [7.59, 6.96, 14.91, 14],
    [7.94, 7.21, 15.13, 13],
    [8.17, 7.37, 14.74, 13],
    [8.44, 7.52, 14.97, 13],
    [8.73, 7.63, 14.65, 12],
    [9.45, 7.79, 14.77, 12],
    [9.89, 7.81, 14.56, 11],
    [10.07, 7.8, 14.05, 10],
    [10.25, 7.8, 12.16, 7],
    [10.62, 7.71, 11.69, 7],
    [11.3, 7.51, 11.71, 8],
    [12, 7.12, 11.97, 0],
  ];

  function diamondAndHead() {
    const points = [];
    // An eight-by-eight square tilted through 45 degrees, above the crown.
    for (let j = 0; j < 8; j++) {
      for (let i = 0; i < 8; i++) {
        points.push({c:10 + (i-j)*.28, r:2.05 + (i+j-7)*.28,
                     sx:.39, sy:.39, angle:45});
      }
    }
    // Each strip bends with the silhouette. Clip only the individual stones,
    // so the brow, nose and chin still read at small sizes.
    for (let j = 0; j < profile.length - 1; j++) {
      const [top, left, right, count] = profile[j];
      const [bottom, nextLeft, nextRight] = profile[j+1];
      const step = (right-left)/count, nextStep = (nextRight-nextLeft)/count;
      for (let i = 0; i < count; i++) {
        const a = left + step*i, b = nextLeft + nextStep*i;
        const x = Math.min(a,b), width = Math.max(a+step,b+nextStep)-x;
        const pct = v => ((v-x)/width*100).toFixed(2) + '%';
        const clip = `polygon(${pct(a)} 0%,${pct(a+step)} 0%,${pct(b+nextStep)} 100%,${pct(b)} 100%)`;
        points.push({c:x + width/2 - .5, r:5 + (top+bottom)/2,
                     sx:width*1.006, sy:(bottom-top)*1.006, angle:0, clip});
      }
    }
    return points;
  }

  // Tile the actual 200 × 184 wordmark. The two 9 × 9 ends and 27 × 8
  // crossbar have one destination for every diamond in the 21 × 18 field.
  function plusSlots() {
    const slots = [];
    function block(x, y, width, height, nx, ny) {
      const w = width / nx * .075, h = height / ny * .075;
      for (let j = 0; j < ny; j++) {
        for (let i = 0; i < nx; i++) {
          slots.push({c: 3 + x * .075 + (i + .5) * w - .5,
                      r: 2.1 + y * .075 + (j + .5) * h - .5, w, h});
        }
      }
    }
    block(51, 0, 63, 64, 9, 9);
    block(0, 64, 200, 59, 27, 8);
    block(51, 123, 63, 61, 9, 9);
    return slots;
  }

  // Pair nearby groups recursively so the colour bands travel together.
  function arrange(tiles, slots, axis = 'r') {
    if (tiles.length === 1) {
      const point = tiles[0], {tile, tone} = point, {c, r, w, h} = slots[0];
      point.plus = {c, r};
      const position = .5 + (c-10 + .62*(r-8.5) + 1.1*Math.sin(.55*(r-8.5)) + .8*(tone-.5)) / 16;
      const band = Math.max(0, Math.min(palette.length - 1, Math.floor(position * palette.length)));
      tile.style.setProperty('--tile-color', palette[band]);
      tile.style.setProperty('--plus-position', 'translate(' + c*100 + '%, ' + r*100 + '%)');
      tile.style.setProperty('--plus-size', 'scale(' + w*1.005 + ', ' + h*1.005 + ')');
      return;
    }
    const other = axis === 'r' ? 'c' : 'r';
    const compare = (a,b) => a[axis] - b[axis] || a[other] - b[other];
    tiles.sort(compare);
    slots.sort(compare);
    const mid = Math.floor(tiles.length / 2);
    arrange(tiles.slice(0,mid), slots.slice(0,mid), other);
    arrange(tiles.slice(mid), slots.slice(mid), other);
  }

  function makeTiles(control) {
    // Same Mulberry32 sequence for tone, size and timing as the supplied study.
    let seed = 20261217;
    function random() {
      seed = (seed + 0x6D2B79F5) | 0;
      let t = Math.imul(seed ^ seed >>> 15, seed | 1);
      t ^= t + Math.imul(t ^ t >>> 7, t | 61);
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    }
    const tiles = diamondAndHead().map(({c,r,sx,sy,angle,clip}) => {
      const tone = random();
      const jitter = Math.round(random() * 42);
      const shade = .5 + .42 * Math.sin(.77 * r + .27 * c + Math.sin(.53 * c));
      const tile = document.createElement('span');
      tile.className = 's-mosaic-tile';
      tile.setAttribute('aria-hidden', 'true');
      tile.style.setProperty('--tile-position', 'translate(' + c*100 + '%, ' + r*100 + '%)');
      if (clip) tile.style.setProperty('--facet', clip);
      tile.style.setProperty('--angle', angle+'deg');
      tile.style.setProperty('--tile-size', 'scale(' + sx + ',' + sy + ')');
      tile.style.setProperty('--light', (.96 - .14*shade + .04*tone).toFixed(2));
      tile.style.setProperty('--fold', (shade>.5 ? 45 : 225)+'deg');
      return {tile, c, r, jitter, tone};
    });
    const slots = plusSlots();
    // The top of the plus forms the diamond without crossing the face.
    arrange(tiles.slice(0,64), slots.slice(0,64));
    arrange(tiles.slice(64), slots.slice(64));
    control.replaceChildren(...tiles.map(({tile}) => tile));
    return tiles;
  }

  function wave(control, tiles, event) {
    let x = columns / 2, y = rows / 2;
    if (Number.isFinite(event?.clientX) && Number.isFinite(event.clientY) &&
        !(event.type === 'click' && event.detail === 0)) {
      const bounds = control.getBoundingClientRect();
      if (bounds.width && bounds.height) {
        x = columns * Math.max(0, Math.min(1, (event.clientX - bounds.left) / bounds.width));
        y = rows * Math.max(0, Math.min(1, (event.clientY - bounds.top) / bounds.height));
      }
    }
    const fromPlus = control.dataset.mosaicState === 'plus';
    for (const point of tiles) {
      const {tile, jitter} = point;
      const {c, r} = fromPlus ? point.plus : point;
      const distance = Math.hypot(c + .5 - x, r + .5 - y);
      tile.style.setProperty('--tile-delay', Math.round(distance * 18 + jitter) + 'ms');
    }
  }

  controls.forEach(control => {
    const wrapper = control.closest('.s-mosaic');
    if (!wrapper) return;
    const tiles = makeTiles(control);

    let hovered = false;
    let enteredAt = -Infinity;
    let keyboardFocus = false;
    let touchPinned = false;
    let explicitState = null;
    let lastInput = 'keyboard';

    const showProfile = () => !reducedMotion.matches &&
      (explicitState !== null ? explicitState : hovered || keyboardFocus || touchPinned);

    const render = event => {
      const fixed = reducedMotion.matches;
      const active = showProfile();
      const state = active ? 'profile' : 'plus';
      if (!fixed && state !== control.dataset.mosaicState) wave(control, tiles, event);
      control.dataset.mosaicState = state;
      control.disabled = fixed;
      wrapper.classList.toggle('is-interactive', !fixed);

      if (fixed) {
        wrapper.setAttribute('role', 'img');
        wrapper.setAttribute('aria-label', staticLabel);
        control.setAttribute('aria-hidden', 'true');
        control.removeAttribute('aria-pressed');
        control.removeAttribute('aria-label');
      } else {
        wrapper.removeAttribute('role');
        wrapper.removeAttribute('aria-label');
        control.removeAttribute('aria-hidden');
        control.setAttribute('aria-pressed', String(active));
        control.setAttribute('aria-label', english ? 'Show a diamond above a head in profile' : 'Raute über einem Kopf im Profil zeigen');
      }
    };

    const reset = () => {
      hovered = false;
      keyboardFocus = false;
      touchPinned = false;
      explicitState = null;
      render();
    };

    control.addEventListener('pointerenter', event => {
      if (reducedMotion.matches || event.pointerType === 'touch') return;
      hovered = true;
      enteredAt = event.timeStamp;
      if (!keyboardFocus) explicitState = null;
      render(event);
    });

    control.addEventListener('pointerleave', event => {
      if (event.pointerType === 'touch') return;
      hovered = false;
      if (!keyboardFocus) explicitState = null;
      render(event);
    });

    control.addEventListener('pointerdown', event => {
      lastInput = event.pointerType === 'touch' ? 'touch' : 'pointer';
      keyboardFocus = false;
    });

    control.addEventListener('focus', () => {
      if (reducedMotion.matches) return;
      keyboardFocus = lastInput === 'keyboard';
      render();
    });

    control.addEventListener('blur', () => {
      keyboardFocus = false;
      touchPinned = false;
      explicitState = null;
      render();
    });

    control.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') lastInput = 'keyboard';
      // Native button activation generates click for Enter and Space.
    });

    control.addEventListener('click', event => {
      if (reducedMotion.matches) return;
      const nextState = !showProfile();
      const touch = event.pointerType === 'touch' || lastInput === 'touch';
      // Don't immediately reverse the entry wave on a quick mouse click.
      if (!touch && hovered && event.detail > 0 && event.timeStamp - enteredAt < 400) return;
      if (touch) {
        hovered = false;
        keyboardFocus = false;
        touchPinned = nextState;
        explicitState = null;
      } else {
        touchPinned = false;
        explicitState = nextState;
      }
      render(event);
    });

    document.addEventListener('keydown', event => {
      if (event.key === 'Tab') lastInput = 'keyboard';
      if (event.key === 'Escape') reset();
    });

    document.addEventListener('pointerdown', event => {
      if (!control.contains(event.target)) reset();
    });

    document.addEventListener('visibilitychange', () => {
      if (document.hidden) reset();
    });

    reducedMotion.addEventListener('change', () => {
      wrapper.classList.remove('is-motion-ready');
      reset();
      requestAnimationFrame(() => {
        if (!reducedMotion.matches) wrapper.classList.add('is-motion-ready');
      });
    });

    render();
    // Establish the initial pose before enabling transition interpolation.
    requestAnimationFrame(() => requestAnimationFrame(() => {
      if (!reducedMotion.matches) wrapper.classList.add('is-motion-ready');
    }));
  });
})();
