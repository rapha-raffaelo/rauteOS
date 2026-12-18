(() => {
  const controls = [...document.querySelectorAll('[data-mosaic-control]')];
  if (!controls.length) return;

  const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
  const english = document.documentElement?.lang === 'en';
  const staticLabel = english ? 'The asymmetric raute+kopf plus' : 'Das versetzte raute+kopf-Plus';
  const columns = 21, rows = 18;
  const palette = ['#ff8b50', '#ff8974', '#ff65b7', '#f5e72d', '#bddf69', '#87d395', '#44ccb6', '#18bdd0'];

  // Both poses use the same three rectangles of the asymmetric 200 × 184 mark.
  const stemLeft = 51, stemWidth = 63;
  function plusBlocks(block, end, across, thickness) {
    block(stemLeft, 0, stemWidth, 64, end, end);
    block(0, 64, 200, 59, across, thickness);
    block(stemLeft, 123, stemWidth, 61, end, end);
  }

  // Each stroke is a ribbon between two contours in the wordmark's own
  // coordinates. Subdivide it into four-sided stones for a continuous morph.
  function lettering() {
    const points = [];
    // Center the plus between the u and the o/p, ignoring the outer k and f ascenders.
    const kopfTop = 552;
    const uBottom = 264, oTop = kopfTop + 70;
    const plusTop = (uBottom + oTop - 184) / 2;
    const unit = (rows - 1) / (kopfTop + 329);
    const center = (columns - 1) / 2;
    let offsetX = 0, offsetY = 0;
    const mix = (a,b,t) => a.map((v,i) => v + t*(b[i]-v));
    const line = (a,b) => t => mix(a,b,t);
    const bend = (a,b,c) => t => mix(mix(a,b,t), mix(b,c,t), t);
    const arc = (x,y,rx,ry,from,to) => t => {
      const rad = (from + (to-from)*t)*Math.PI/180;
      return [x + rx*Math.cos(rad), y + ry*Math.sin(rad)];
    };
    function stone(vertices) {
      // Match the clockwise corners of the square in the resting plus.
      // Opposite winding would pinch a stone shut halfway through the morph.
      const [a,b,c] = vertices;
      if ((b[0]-a[0])*(c[1]-a[1]) < (b[1]-a[1])*(c[0]-a[0])) vertices.reverse();
      const sums = vertices.map(([x,y])=>x+y);
      const first = sums.indexOf(Math.min(...sums));
      vertices = vertices.slice(first).concat(vertices.slice(0,first));
      const xs = vertices.map(p=>p[0]), ys = vertices.map(p=>p[1]);
      const x = Math.min(...xs), y = Math.min(...ys);
      const w = Math.max(...xs)-x, h = Math.max(...ys)-y;
      const pct = n => (100*n).toFixed(2)+'%';
      const polygon = vertices.map(([a,b])=>pct((a-x)/w)+' '+pct((b-y)/h)).join(',');
      points.push({c:center + (offsetX+x+w/2)*unit, r:(offsetY+y+h/2)*unit,
                   sx:w*unit*1.018, sy:h*unit*1.018, clip:'polygon('+polygon+')'});
    }
    function stroke(n, outside, inside, bands=2) {
      for (let i=0; i<n; i++) {
        const a=outside(i/n), b=outside((i+1)/n), c=inside(i/n), d=inside((i+1)/n);
        for (let j=0; j<bands; j++) {
          const t=j/bands, u=(j+1)/bands;
          stone([mix(a,c,t), mix(b,d,t), mix(b,d,u), mix(a,c,u)]);
        }
      }
    }
    const stem = (x,y,w,h,n) => stroke(n,line([x,y],[x,y+h]),line([x+w,y],[x+w,y+h]));
    const bar = (x,y,w,h,n,bands) => stroke(n,line([x,y],[x+w,y]),line([x,y+h],[x+w,y+h]),bands);
    const bowl = (cx,dir) => stroke(20, arc(cx,167,dir*102,97,-57,-303),
                                       arc(cx,167,dir*50,48,0,-360));

    // raute
    offsetX = -862/2;
    stem(0,74,61,186,6);
    stroke(3,bend([60,96],[77,68],[113,71]),bend([60,164],[62,120],[113,124]));
    bowl(212,1);
    stem(262,74,62,186,6);
    stem(337,74,61,108,4);
    stroke(10,arc(417,182,80,82,180,47),arc(434,182,36,33,180,0));
    stem(470,74,61,186,6);
    stem(546,0,62,193,6);
    bar(608,74,44,49,2);
    stroke(5,bend([546,193],[546,279],[652,259]),bend([608,193],[608,221],[652,210]));
    stroke(21,arc(755,167,107,97,20,369),arc(755,167,49,50,40,377));
    bar(704,147,101,35,4,1);

    // Align the vertical stem with both words, allowing the longer right arm to extend.
    offsetX = -(stemLeft + stemWidth/2);
    offsetY = plusTop;
    plusBlocks(bar, 2, 7, 2);

    // kopf
    offsetX = -729/2;
    offsetY = kopfTop;
    stem(0,0,60,260,8);
    stroke(6,line([60,138],[128,74]),line([60,202],[203,74]));
    stroke(5,line([82,183],[135,260]),line([122,147],[202,260]));
    stroke(24,arc(278,167,107,97,0,360),arc(278,167,49,48,0,360));
    stem(389,74,60,255,9);
    bowl(499,-1);
    stem(624,122,62,138,5);
    bar(597,74,132,49,4);
    stroke(6,bend([619,74],[604,-18],[729,-12]),bend([681,74],[670,34],[729,40]));
    return points;
  }

  // Tile the actual 200 × 184 wordmark. The two 9 × 9 ends and 27 × 8
  // crossbar have one destination for every stone in the 21 × 18 field.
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
    plusBlocks(block, 9, 27, 8);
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
    const tiles = lettering().map(({c,r,sx,sy,clip}) => {
      const tone = random();
      const jitter = Math.round(random() * 42);
      const shade = .5 + .42 * Math.sin(.77 * r + .27 * c + Math.sin(.53 * c));
      const tile = document.createElement('span');
      tile.className = 's-mosaic-tile';
      tile.setAttribute('aria-hidden', 'true');
      tile.style.setProperty('--tile-position', 'translate(' + c*100 + '%, ' + r*100 + '%)');
      tile.style.setProperty('--facet', clip);
      tile.style.setProperty('--tile-size', 'scale(' + sx + ',' + sy + ')');
      tile.style.setProperty('--light', (.96 - .14*shade + .04*tone).toFixed(2));
      tile.style.setProperty('--fold', (shade>.5 ? 45 : 225)+'deg');
      return {tile, c, r, jitter, tone};
    });
    const slots = plusSlots();
    // Match the stacked lettering to nearby parts of the resting plus.
    arrange(tiles.slice(), slots);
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

    const showWords = () => !reducedMotion.matches &&
      (explicitState !== null ? explicitState : hovered || keyboardFocus || touchPinned);

    const render = event => {
      const fixed = reducedMotion.matches;
      const active = showWords();
      const state = active ? 'words' : 'plus';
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
        control.setAttribute('aria-label', english ? 'Show the raute+kopf wordmark on three lines' : '„raute+kopf“ auf drei Zeilen anzeigen');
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
      const nextState = !showWords();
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
