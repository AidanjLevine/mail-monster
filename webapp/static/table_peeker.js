document.addEventListener('DOMContentLoaded', function () {
  var peeker = document.getElementById('table-peeker');
  // Anchors to .table-card, not a single <table>, since the sender list is now
  // split into two separate <table> elements (Bulk / Other groups). .table-card
  // has zero padding and both tables are full-width with no side margin, so its
  // left/right edges are identical to either table's -- and its bottom correctly
  // spans the combined height of both groups for buildSpots() below.
  var tableEl = document.querySelector('.table-card');
  if (!peeker || !tableEl) return;

  var IMG = '/static/img/';
  var PEAK_LEFT = IMG + 'monster_peakleftUL.gif';
  var PEAK_RIGHT = IMG + 'monster_peakrightUL.gif';
  var BLINK_LEFT = IMG + 'monster_blinkleft.gif';
  var BLINK_RIGHT = IMG + 'monster_blinkright.gif';
  var HIDE_LEFT = IMG + 'monster_hideleftUL.gif';
  var HIDE_RIGHT = IMG + 'monster_hiderightUL.gif';

  [PEAK_LEFT, PEAK_RIGHT, BLINK_LEFT, BLINK_RIGHT, HIDE_LEFT, HIDE_RIGHT].forEach(function (src) {
    var preload = new Image();
    preload.src = src;
  });

  // ---- TUNABLE CONSTANTS. Tune these and refresh. ----
  var FIRST_PEEK_TOP_PX = 390;     // document-Y (px from the top of the page) of the first peek spot
  var ACTIVE_HALF_WIDTH_PX = 150;  // active/visible window extends this far above and below a spot's
                                    // top (300px total visible window per spot)
  var WAIT_GAP_PX = 350;           // dead space between one spot's active window ending and the next
                                    // spot's beginning, where he's fully hidden
  var PEEK_SPACING_PX = ACTIVE_HALF_WIDTH_PX * 2 + WAIT_GAP_PX; // derived: visible window + wait gap,
                                    // keeps spots spaced far enough apart to fit both with no overlap
  var PEAK_MS = 500;               // pop-out hold before switching to the blink loop; real gif length is ~350-400ms
  var HIDE_MS = 400;                // hide hold before the spot is considered gone; real gif length is ~400ms
  var DEBOUNCE_MS = 150;           // quiet time after the last scroll event before evaluating the active spot
  var USE_HIDE_ANIMATION = true;   // false = skip hide phase, pop the new spot's side directly
  var PEEK_GAP_PX = 0;              // extra breathing room between the table's visible border and the
                                     // monster's nearest visible pixel; 0 = his head sits flush ON the border
  var SPRITE_WIDTH = 128;           // matches the actual asset canvas size
  var MIN_MARGIN_PX = SPRITE_WIDTH + PEEK_GAP_PX; // minimum side margin required to show him at all

  // The peek/blink artwork isn't flush with the sprite's own 128x128 canvas edges --
  // there's transparent padding baked into the frame. These are the local-x pixel
  // columns (within the sprite's own box) of the character's actual visible "meeting"
  // edge, measured from the asset files' opaque pixel bounding boxes (cross-checked
  // against the union of every frame, not just one, to rule out a partial-frame read):
  //   monster_peakleftUL/blinkleft.gif:   opaque x=[29,64]  -> right-most visible column 64
  //   monster_peakrightUL/blinkright.gif: opaque x=[63,98]  -> left-most visible column 63
  // Anchoring to the canvas's own edge (0 or 128) instead of these left him floating
  // ~63px further from the table than intended -- this was the "invisible wall" bug.
  var LEFT_VISIBLE_EDGE_PX = 64;
  var RIGHT_VISIBLE_EDGE_PX = 63;

  var SRC = {
    left: { peak: PEAK_LEFT, blink: BLINK_LEFT, hide: HIDE_LEFT },
    right: { peak: PEAK_RIGHT, blink: BLINK_RIGHT, hide: HIDE_RIGHT }
  };

  var spots = [];               // [{ top, side }], regenerated on load + resize
  var currentSpotIndex = null;  // index into spots[] currently shown, or null if hidden
  var animating = false;        // true while a pop/hide sequence is actively playing
  var pendingIndex = undefined; // undefined = nothing pending; index or null = latest requested target
  var hasRoom = false;          // whether both side margins are wide enough to show him at all

  function docScrollX() {
    return window.pageXOffset || document.documentElement.scrollLeft || 0;
  }

  function docScrollY() {
    return window.pageYOffset || document.documentElement.scrollTop || 0;
  }

  function restartGif(src) {
    peeker.src = ''; // clearing then reassigning restarts a gif from frame 1
    peeker.src = src;
  }

  // Builds the list of peek spots, spaced down the page from FIRST_PEEK_TOP_PX,
  // covering from the top of the table down to just past its bottom.
  function buildSpots() {
    var rect = tableEl.getBoundingClientRect();
    var bottomDoc = rect.bottom + docScrollY();
    var list = [];
    var i = 0;
    var y = FIRST_PEEK_TOP_PX;
    while (y <= bottomDoc + PEEK_SPACING_PX) {
      list.push({ top: y, side: (i % 2 === 0) ? 'left' : 'right' });
      i++;
      y = FIRST_PEEK_TOP_PX + i * PEEK_SPACING_PX;
    }
    return list;
  }

  // Margin availability is purely a viewport concern (does the table currently
  // have enough side space?), independent of scroll position.
  function updateMargins() {
    var rect = tableEl.getBoundingClientRect();
    var leftMargin = rect.left;
    var rightMargin = window.innerWidth - rect.right;
    hasRoom = leftMargin >= MIN_MARGIN_PX && rightMargin >= MIN_MARGIN_PX;
  }

  // Positions the peeker at a spot's fixed document-Y, and horizontally against
  // the table's CURRENT edge (converted from viewport-relative to document-relative
  // via scrollX, so it stays correctly anchored to the table's real border). Uses
  // each side's VISIBLE_EDGE_PX, not the sprite's raw canvas edge, so the character
  // himself (not his transparent padding) lands PEEK_GAP_PX from the table border.
  function positionFor(spot) {
    var rect = tableEl.getBoundingClientRect();
    var sx = docScrollX();
    peeker.style.top = spot.top + 'px';
    if (spot.side === 'left') {
      peeker.style.left = (rect.left + sx - PEEK_GAP_PX - LEFT_VISIBLE_EDGE_PX) + 'px';
    } else {
      peeker.style.left = (rect.right + sx + PEEK_GAP_PX - RIGHT_VISIBLE_EDGE_PX) + 'px';
    }
    peeker.style.right = '';
  }

  // Finds the spot nearest to the current viewport-center's document position,
  // or null if none are within ACTIVE_HALF_WIDTH_PX (i.e. the user has scrolled into
  // a gap between spots, or above/below all of them).
  function currentTargetIndex() {
    if (spots.length === 0) return null;
    var referenceY = docScrollY() + window.innerHeight / 2;
    var nearest = 0;
    var nearestDist = Math.abs(referenceY - spots[0].top);
    for (var i = 1; i < spots.length; i++) {
      var d = Math.abs(referenceY - spots[i].top);
      if (d < nearestDist) {
        nearest = i;
        nearestDist = d;
      }
    }
    return (nearestDist <= ACTIVE_HALF_WIDTH_PX) ? nearest : null;
  }

  function playPeak(index, onDone) {
    var spot = spots[index];
    positionFor(spot);
    peeker.style.display = 'block';
    peeker.alt = 'Mail Monster, peeking';
    restartGif(SRC[spot.side].peak);
    setTimeout(function () {
      peeker.alt = 'Mail Monster, watching';
      restartGif(SRC[spot.side].blink);
      onDone();
    }, PEAK_MS);
  }

  function playHide(index, onDone) {
    var spot = spots[index];
    peeker.alt = 'Mail Monster, hiding';
    restartGif(SRC[spot.side].hide);
    setTimeout(function () {
      peeker.style.display = 'none';
      onDone();
    }, HIDE_MS);
  }

  function transitionTo(targetIndex) {
    if (targetIndex === currentSpotIndex) return;
    animating = true;

    function finish() {
      currentSpotIndex = targetIndex;
      animating = false;
      checkPending();
    }

    if (targetIndex === null) {
      if (USE_HIDE_ANIMATION && currentSpotIndex !== null) {
        playHide(currentSpotIndex, finish);
      } else {
        peeker.style.display = 'none';
        finish();
      }
      return;
    }

    if (USE_HIDE_ANIMATION && currentSpotIndex !== null) {
      playHide(currentSpotIndex, function () {
        playPeak(targetIndex, finish);
      });
    } else {
      playPeak(targetIndex, finish);
    }
  }

  function checkPending() {
    if (pendingIndex !== undefined && pendingIndex !== currentSpotIndex) {
      var next = pendingIndex;
      pendingIndex = undefined;
      transitionTo(next);
    } else {
      pendingIndex = undefined;
    }
  }

  function requestTarget(targetIndex) {
    if (!hasRoom) return;
    if (targetIndex === currentSpotIndex && !animating) return;
    if (animating) {
      pendingIndex = targetIndex;
      return;
    }
    transitionTo(targetIndex);
  }

  var scrollDebounceTimer = null;
  function onScroll() {
    if (scrollDebounceTimer) clearTimeout(scrollDebounceTimer);
    scrollDebounceTimer = setTimeout(function () {
      requestTarget(currentTargetIndex());
    }, DEBOUNCE_MS);
  }

  var resizeDebounceTimer = null;
  function onResize() {
    if (resizeDebounceTimer) clearTimeout(resizeDebounceTimer);
    resizeDebounceTimer = setTimeout(function () {
      spots = buildSpots();
      updateMargins();
      if (!hasRoom) {
        peeker.style.display = 'none';
        currentSpotIndex = null;
        animating = false;
        pendingIndex = undefined;
        return;
      }
      if (currentSpotIndex !== null && !animating) {
        positionFor(spots[currentSpotIndex]); // re-align horizontally if the table moved
      }
      requestTarget(currentTargetIndex());
    }, DEBOUNCE_MS);
  }

  window.addEventListener('scroll', onScroll, { passive: true });
  window.addEventListener('resize', onResize);

  // ---- Initial state ----
  spots = buildSpots();
  updateMargins();
  if (hasRoom) {
    requestTarget(currentTargetIndex());
  }
});
