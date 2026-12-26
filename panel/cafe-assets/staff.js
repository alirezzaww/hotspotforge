'use strict';

const isPersian = document.documentElement.lang === 'fa';
const messages = {
    issuing: isPersian
        ? 'در حال صدور…'
        : 'Issuing vouchers...',
    issue: isPersian
        ? 'صدور کارت اینترنت'
        : 'Issue vouchers',
    copied: isPersian
        ? 'نام کاربری و رمز کپی شد.'
        : 'Username and password copied.',
    copyFailed: isPersian
        ? 'کپی خودکار ممکن نیست؛ نام و رمز روی کارت را انتخاب و کپی کنید.'
        : 'Automatic copying failed. Copy the credentials manually.',
    printFailed: isPersian
        ? 'قالب چاپ بارگذاری نشد؛ صفحه را تازه کنید.'
        : 'Print stylesheet failed to load. Refresh the page.',
};
const search = document.querySelector('#search');
const filter = document.querySelector('#filter');
function filterCards() {
  const query = search ? search.value.trim().toLowerCase() : '';
  const mode = filter ? filter.value : 'all';
  let visible = 0;
  document.querySelectorAll('[data-voucher]').forEach(row => {
    const state = row.dataset.status;
    const allowed = mode === 'all' || (mode === 'usable' && ['ready','valid','online'].includes(state)) || (mode === 'ended' && ['ended','disabled','review'].includes(state)) || mode === state;
    row.hidden = !allowed || !row.dataset.name.includes(query);
    if (!row.hidden) visible++;
  });
  const empty = document.querySelector('#empty-list');
  if (empty) empty.hidden = visible !== 0;
}
if (search) search.addEventListener('input', filterCards);
if (filter) filter.addEventListener('change', () => {
  if (filter.dataset.history !== '1' && ['all','ended'].includes(filter.value)) {
    const url = new URL('/cafe-pilot.php', location.origin);
    url.searchParams.set('history','1');
    location.assign(url.href);
    return;
  }
  filterCards();
});
filterCards();
document.querySelectorAll('[data-confirm]').forEach(form => form.addEventListener('submit', event => {
  if (!window.confirm(form.dataset.confirm)) event.preventDefault();
}));
const issue = document.querySelector('#issue-form');
if (issue) issue.addEventListener('submit', () => {
  const button = issue.querySelector('button[type="submit"]');
  button.disabled = true;
  button.textContent = messages.issuing;
});
window.addEventListener('pageshow', () => {
  const button = document.querySelector('#issue-form button[type="submit"]');
  if (button && !document.querySelector('#quantity').disabled) { button.disabled = false; button.textContent = messages.issue; }
});
document.querySelectorAll('[data-print]').forEach(button => button.addEventListener('click', () => window.print()));
document.querySelectorAll('[data-copy]').forEach(button => button.addEventListener('click', async () => {
  const toast = document.querySelector('#toast');
  try {
    await navigator.clipboard.writeText(button.dataset.copy);
    toast.textContent = messages.copied;
  } catch { toast.textContent = messages.copyFailed; }
  toast.hidden = false;
  setTimeout(() => { toast.hidden = true; }, 3500);
}));

// Selected print size is remembered in this browser. No inline CSS or external service is used.
const paperSelect = document.querySelector('#paper-size');
if (paperSelect) {
  const files = {receipt80:'print-receipt80.css', receipt58:'print-receipt58.css', business:'print-business.css', a4:'print-a4.css'};
  const style = document.querySelector('#paper-style');
  const buttons = document.querySelectorAll('[data-print]');
  function applyPaper(value) {
    if (!Object.prototype.hasOwnProperty.call(files, value)) value = 'receipt80';
    paperSelect.value = value;
    document.body.dataset.paper = value;
    const href = '/cafe-assets/' + files[value] + '?v=20261129';
    if (style.getAttribute('href') !== href) {
      buttons.forEach(button => { button.disabled = true; });
      style.onload = () => { buttons.forEach(button => { button.disabled = false; }); };
      style.onerror = () => {
        const toast = document.querySelector('#toast');
        toast.textContent = messages.printFailed;
        toast.hidden = false;
      };
      style.setAttribute('href', href);
    }
    try { localStorage.setItem('cafe-paper-size', value); } catch (_) {}
  }
  let chosen = 'receipt80';
  try { chosen = localStorage.getItem('cafe-paper-size') || chosen; } catch (_) {}
  applyPaper(chosen);
  paperSelect.addEventListener('change', () => applyPaper(paperSelect.value));
}
