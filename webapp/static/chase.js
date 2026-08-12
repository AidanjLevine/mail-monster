document.addEventListener('DOMContentLoaded', function () {
  var band = document.getElementById('chase-band');
  var spam = document.getElementById('chase-spam');
  var monster = document.getElementById('chase-monster');
  if (!band || !spam || !monster) return;

  var IMG = '/static/img/';
  var SPAM_IDLE = IMG + 'spam_idle.gif';
  var SPAM_SHOCKED = IMG + 'spam_shocked_unlooped.gif';
  var SPAM_RUNRIGHT = IMG + 'spam_runningright.gif';
  var SPAM_RUNLEFT = IMG + 'spam_runningleft.gif';
  var MONSTER_WALKRIGHT = IMG + 'monster_walkright.gif';
  var MONSTER_SCAREFRONT = IMG + 'monster_scarefront.gif';
  var MONSTER_SCARERIGHT = IMG + 'monster_scareright.gif';
  var MONSTER_SCARELEFT = IMG + 'monster_scareleft.gif';

  [SPAM_IDLE, SPAM_SHOCKED, SPAM_RUNRIGHT, SPAM_RUNLEFT,
    MONSTER_WALKRIGHT, MONSTER_SCAREFRONT, MONSTER_SCARERIGHT, MONSTER_SCARELEFT
  ].forEach(function (src) {
    var preload = new Image();
    preload.src = src;
  });

  // Shared pace: read --monster-walk-duration so this scene's speed stays linked
  // to the home page walk-in if that variable is ever tuned.
  var walkDurationRaw = getComputedStyle(document.documentElement)
    .getPropertyValue('--monster-walk-duration').trim();
  var HOME_WALK_MS = parseFloat(walkDurationRaw) * (walkDurationRaw.indexOf('ms') === -1 ? 1000 : 1);
  if (!HOME_WALK_MS || isNaN(HOME_WALK_MS)) HOME_WALK_MS = 4000; // fallback if the var is ever missing

  // ---- TUNABLE CONSTANTS (ms and px). Tune these and refresh. ----
  var SCENE_START_DELAY_MS = 300;   // brief pause before the monster starts walking in
  var WALK_IN_MS = HOME_WALK_MS;    // monster's walk-in, off-left to face-off spot
  var FACEOFF_GAP_PX = 20;          // gap between monster and spam at face-off
  var FACEOFF_PAUSE_MS = 800;       // pause on face-off pose before the shock
  var SHOCK_MS = 2700;              // shocked-pose hold; the gif's real length is ~2500ms
  var CHASE_GAP_PX = 150;           // gap kept between spam (ahead) and monster (behind), every crossing
  var CHASE_MS = HOME_WALK_MS;      // reference: time for a FULL band-width crossing
  var BETWEEN_CROSSING_MS = 1500;   // pause between crossings, band empty
  var SPRITE_WIDTH = 128;           // matches the actual asset size
  var EXIT_SAFETY_MARGIN_PX = 24;   // extra clearance past the strict minimum overshoot

  function bandWidth() {
    return band.clientWidth;
  }

  function centerLeft() {
    return bandWidth() / 2 - SPRITE_WIDTH / 2;
  }

  // How far past the true edge the LEADING sprite must land so that the
  // TRAILING sprite (CHASE_GAP_PX behind it) is *itself* still fully past the
  // edge, not just the leader. If the leader only overshot by, say, 32px while
  // the gap is 150px, the trailer would end up 118px still on-screen -- that
  // was the bug. Overshooting by sprite-width + gap + a safety margin means
  // the trailer ends at least a full sprite-width past the true edge.
  function exitOvershoot() {
    return SPRITE_WIDTH + CHASE_GAP_PX + EXIT_SAFETY_MARGIN_PX;
  }

  function rightExitTarget() {
    return bandWidth() + exitOvershoot();
  }

  function leftExitTarget() {
    return -exitOvershoot();
  }

  // How long a crossing of a given pixel distance takes, at the pace implied by
  // "CHASE_MS to cross one full band width" -- keeps speed constant across legs
  // of different lengths (the first leg is shorter than the two full-width legs).
  function chaseDuration(distancePx) {
    var speedPxPerMs = bandWidth() / CHASE_MS;
    return distancePx / speedPxPerMs;
  }

  function placeInstant(el, leftPx) {
    el.style.transition = 'none';
    el.style.left = leftPx + 'px';
    void el.offsetWidth; // force reflow so this commits before transitions are re-enabled
  }

  function animateTo(el, leftPx, durationMs, easing) {
    el.style.transition = 'left ' + durationMs + 'ms ' + easing;
    el.style.left = leftPx + 'px';
  }

  function restartGif(el, src) {
    el.src = ''; // clearing then reassigning restarts a gif from frame 1
    el.src = src;
  }

  // ---- Initial placement (instant, no animation) ----
  placeInstant(spam, centerLeft());
  spam.src = SPAM_IDLE;
  placeInstant(monster, leftExitTarget());
  monster.src = MONSTER_WALKRIGHT;

  setTimeout(walkIn, SCENE_START_DELAY_MS);

  function walkIn() {
    var restingLeft = centerLeft() - SPRITE_WIDTH - FACEOFF_GAP_PX;
    animateTo(monster, restingLeft, WALK_IN_MS, 'ease-out');
    setTimeout(faceOff, WALK_IN_MS);
  }

  function faceOff() {
    monster.src = MONSTER_SCAREFRONT;
    setTimeout(shock, FACEOFF_PAUSE_MS);
  }

  function shock() {
    restartGif(spam, SPAM_SHOCKED);
    setTimeout(chaseRight1, SHOCK_MS);
  }

  // Leg 1: exit right, starting from the face-off positions (shorter than a full
  // band-width crossing, since they start roughly in the middle of the band).
  function chaseRight1() {
    var spamStart = centerLeft();
    var monsterStart = spamStart - CHASE_GAP_PX;
    placeInstant(monster, monsterStart);

    monster.src = MONSTER_SCARERIGHT;
    restartGif(spam, SPAM_RUNRIGHT);

    var spamEnd = rightExitTarget();
    var travel = spamEnd - spamStart; // same distance for both sprites -- keeps the gap constant
    var duration = chaseDuration(travel);

    animateTo(spam, spamEnd, duration, 'linear');
    animateTo(monster, monsterStart + travel, duration, 'linear'); // = spamEnd - CHASE_GAP_PX, fully off-screen

    setTimeout(chaseLeft, duration + BETWEEN_CROSSING_MS);
  }

  // Leg 2: re-enter from off-right, exit off-left (full band-width crossing).
  function chaseLeft() {
    var spamStart = rightExitTarget();
    var monsterStart = spamStart + CHASE_GAP_PX;
    placeInstant(spam, spamStart);
    placeInstant(monster, monsterStart);

    monster.src = MONSTER_SCARELEFT;
    restartGif(spam, SPAM_RUNLEFT);

    var spamEnd = leftExitTarget();
    var travel = spamStart - spamEnd;
    var duration = chaseDuration(travel);

    animateTo(spam, spamEnd, duration, 'linear');
    animateTo(monster, monsterStart - travel, duration, 'linear'); // = spamEnd + CHASE_GAP_PX, fully off-screen

    setTimeout(chaseRight2, duration + BETWEEN_CROSSING_MS);
  }

  // Leg 3: re-enter from off-left, exit off-right (full band-width crossing),
  // then end the scene.
  function chaseRight2() {
    var spamStart = leftExitTarget();
    var monsterStart = spamStart - CHASE_GAP_PX;
    placeInstant(spam, spamStart);
    placeInstant(monster, monsterStart);

    monster.src = MONSTER_SCARERIGHT;
    restartGif(spam, SPAM_RUNRIGHT);

    var spamEnd = rightExitTarget();
    var travel = spamEnd - spamStart;
    var duration = chaseDuration(travel);

    animateTo(spam, spamEnd, duration, 'linear');
    animateTo(monster, monsterStart + travel, duration, 'linear'); // = spamEnd - CHASE_GAP_PX, fully off-screen

    setTimeout(endScene, duration);
  }

  // Scene is over: hide both sprites so nothing is left visible or looping.
  // display:none also stops gif playback entirely, not just visibility.
  function endScene() {
    spam.style.display = 'none';
    monster.style.display = 'none';
  }
});
