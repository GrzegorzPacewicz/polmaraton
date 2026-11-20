import { getCountdowns } from './state.js';

export function updateCountdown() {
  document.getElementById('countdowns').innerHTML = getCountdowns().map(c => `
    <div class="countdown${c.main ? '' : ' secondary'}">
      <div class="cd-label">${c.label}</div>
      <div class="cd-num">${c.days}</div>
      <div class="cd-unit">dni</div>
      <div class="cd-sep">·</div>
      <div class="cd-num">${Math.ceil(c.days / 7)}</div>
      <div class="cd-unit">tyg</div>
    </div>`).join('');
}
