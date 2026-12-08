/* QuizGenius UI interactions */

const prefersReducedMotion =
  window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

// ── Topic chip → fill input ──────────────────────────────────
const topicInput = document.getElementById('topic');
const topicCounter = document.getElementById('topicCounter');

function updateTopicCounter() {
  if (!topicInput || !topicCounter) return;
  const max = parseInt(topicInput.getAttribute('maxlength'), 10) || 120;
  const len = topicInput.value.length;
  // Only show the counter once it matters, to keep the form calm.
  topicCounter.textContent = len > max * 0.7 ? len + ' / ' + max : '';
  topicCounter.classList.toggle('near-limit', len >= max);
}

if (topicInput) {
  topicInput.addEventListener('input', updateTopicCounter);
  updateTopicCounter();
}

document.querySelectorAll('.topic-chip').forEach(chip => {
  chip.addEventListener('click', () => {
    if (!topicInput) return;
    topicInput.value = chip.dataset.topic;
    topicInput.focus();
    updateTopicCounter();
  });
});

// ── Quiz form: loading overlay + prevent double-submit ───────
const quizForm = document.getElementById('quizForm');
const loadingOverlay = document.getElementById('loadingOverlay');

if (quizForm) {
  quizForm.addEventListener('submit', function (e) {
    if (!topicInput || !topicInput.value.trim()) {
      e.preventDefault();
      topicInput && topicInput.focus();
      topicInput && topicInput.classList.add('is-invalid');
      return;
    }

    const count = this.querySelector('input[name="question_count"]:checked');
    const sub = document.getElementById('loadingSub');
    if (sub && count) {
      sub.textContent = 'Our AI is writing ' + count.value + ' questions on "' +
        topicInput.value.trim() + '". This takes a few seconds.';
    }
    if (loadingOverlay) loadingOverlay.classList.add('active');

    const btn = this.querySelector('button[type="submit"]');
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner"></span> Generating quiz...';
    }
  });

  if (topicInput) {
    topicInput.addEventListener('input', () => topicInput.classList.remove('is-invalid'));
  }
}

// If the user comes back with the browser's back button, the page may be
// restored from cache with the overlay still showing. Reset it.
window.addEventListener('pageshow', function (event) {
  if (!event.persisted) return;
  if (loadingOverlay) loadingOverlay.classList.remove('active');
  document.querySelectorAll('button[type="submit"][disabled]').forEach(btn => {
    btn.disabled = false;
    if (btn.dataset.label) btn.innerHTML = btn.dataset.label;
  });
});
document.querySelectorAll('button[type="submit"]').forEach(btn => {
  btn.dataset.label = btn.innerHTML;
});

// ── Result form: require every answer before submit ──────────
const resultForm = document.getElementById('resultForm');
if (resultForm) {
  resultForm.addEventListener('submit', function (e) {
    const questions = this.querySelectorAll('.question-card');
    let firstUnanswered = null;

    questions.forEach((card, i) => {
      const radios = this.querySelectorAll(`input[name="question_${i}"]`);
      const answered = Array.from(radios).some(r => r.checked);
      card.classList.toggle('is-missing', !answered);
      if (!answered && firstUnanswered === null) firstUnanswered = card;
    });

    if (firstUnanswered) {
      e.preventDefault();
      const msg = document.getElementById('validationMsg');
      if (msg) msg.classList.add('visible');
      firstUnanswered.scrollIntoView({
        behavior: prefersReducedMotion ? 'auto' : 'smooth',
        block: 'center',
      });
      const firstRadio = firstUnanswered.querySelector('input[type="radio"]');
      if (firstRadio) firstRadio.focus({ preventScroll: true });
      return;
    }

    const btn = this.querySelector('button[type="submit"]');
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner"></span> Submitting...';
    }
  });

  resultForm.addEventListener('change', function (e) {
    const card = e.target.closest('.question-card');
    if (card) card.classList.remove('is-missing');
    if (!this.querySelector('.question-card.is-missing')) {
      const msg = document.getElementById('validationMsg');
      if (msg) msg.classList.remove('visible');
    }
  });
}

// ── Score ring animation ─────────────────────────────────────
function scoreBand(pct) {
  if (pct >= 70) return 'var(--success)';
  if (pct >= 40) return 'var(--warning)';
  return 'var(--danger)';
}

const scoreRing = document.getElementById('scoreRingFill');
if (scoreRing) {
  const pct = parseFloat(scoreRing.dataset.pct) || 0;
  const circ = 2 * Math.PI * 54;
  const color = scoreBand(pct);
  scoreRing.style.strokeDasharray = circ;
  scoreRing.style.strokeDashoffset = circ;
  scoreRing.style.stroke = color;
  requestAnimationFrame(() => {
    setTimeout(() => {
      scoreRing.style.strokeDashoffset = circ - (pct / 100) * circ;
    }, prefersReducedMotion ? 0 : 200);
  });

  const pctEl = document.getElementById('scorePct');
  if (pctEl) pctEl.style.color = color;
}

// ── Answer review filter (result page) ───────────────────────
const filterChips = document.querySelectorAll('.filter-chip[data-filter]');
filterChips.forEach(chip => {
  chip.addEventListener('click', () => {
    const filter = chip.dataset.filter;
    filterChips.forEach(c => {
      const on = c === chip;
      c.classList.toggle('active', on);
      c.setAttribute('aria-pressed', on ? 'true' : 'false');
    });
    document.querySelectorAll('.question-result').forEach(card => {
      const show =
        filter === 'all' ||
        (filter === 'correct' && card.classList.contains('is-correct')) ||
        (filter === 'incorrect' && card.classList.contains('is-incorrect'));
      card.hidden = !show;
    });
  });
});

// ── Dashboard bars: grow in on load ──────────────────────────
function growBars(selector, property) {
  document.querySelectorAll(selector).forEach(bar => {
    const pct = Math.max(0, Math.min(100, parseFloat(bar.dataset.pct) || 0));
    // Keep a sliver visible for 0% so the slot doesn't look empty.
    const target = Math.max(pct, property === 'height' ? 2 : 0) + '%';
    if (prefersReducedMotion) {
      bar.style[property] = target;
    } else {
      setTimeout(() => { bar.style[property] = target; }, 150);
    }
  });
}

growBars('.perf-bar-fill[data-pct]', 'width');
growBars('.trend-bar[data-pct]', 'height');

// ── Auth forms: show/hide password, Caps Lock hint, strength, loading ──
document.querySelectorAll('[data-toggle-password]').forEach(btn => {
  btn.addEventListener('click', () => {
    const input = document.getElementById(btn.dataset.togglePassword);
    if (!input) return;
    const show = input.type === 'password';
    input.type = show ? 'text' : 'password';
    btn.setAttribute('aria-pressed', show ? 'true' : 'false');
    btn.setAttribute('aria-label', show ? 'Hide password' : 'Show password');
    btn.title = show ? 'Hide password' : 'Show password';
    input.focus();
  });
});

document.querySelectorAll('[data-password-input]').forEach(input => {
  const warn = document.getElementById(input.id + '-caps');
  const check = e => {
    if (!warn || typeof e.getModifierState !== 'function') return;
    warn.textContent = e.getModifierState('CapsLock') ? 'Caps Lock is on.' : '';
  };
  input.addEventListener('keydown', check);
  input.addEventListener('keyup', check);
  input.addEventListener('blur', () => { if (warn) warn.textContent = ''; });
});

function passwordStrength(value) {
  if (!value) return 0;
  if (value.length < 8) return 1;
  let variety = 0;
  if (/[a-z]/.test(value)) variety++;
  if (/[A-Z]/.test(value)) variety++;
  if (/\d/.test(value)) variety++;
  if (/[^A-Za-z0-9]/.test(value)) variety++;
  if (value.length >= 12 && variety >= 3) return 4;
  if (variety >= 3) return 3;
  return 2;
}

document.querySelectorAll('[data-strength-for]').forEach(meter => {
  const input = document.getElementById(meter.dataset.strengthFor);
  const label = document.getElementById(input ? input.getAttribute('aria-describedby').split(' ').pop() : '');
  const texts = [
    'Use at least 8 characters.',
    'Too short: use at least 8 characters.',
    'Okay. Mixing upper case, numbers or symbols makes it stronger.',
    'Good password.',
    'Strong password.',
  ];
  if (!input) return;
  const update = () => {
    const level = passwordStrength(input.value);
    meter.dataset.level = String(level);
    if (label) label.textContent = texts[level];
  };
  input.addEventListener('input', update);
  update();
});

document.querySelectorAll('[data-auth-form]').forEach(form => {
  form.addEventListener('submit', e => {
    // Light client-side check; the server validates again.
    const missing = Array.from(form.querySelectorAll('input[required]')).find(i => !i.value.trim());
    if (missing) {
      e.preventDefault();
      missing.classList.add('is-invalid');
      missing.focus();
      return;
    }
    const btn = form.querySelector('button[type="submit"]');
    if (btn) {
      btn.disabled = true;
      btn.innerHTML = '<span class="spinner"></span> ' + (btn.dataset.loadingText || 'Please wait...');
    }
  });
  form.querySelectorAll('input').forEach(i =>
    i.addEventListener('input', () => i.classList.remove('is-invalid')));
});
